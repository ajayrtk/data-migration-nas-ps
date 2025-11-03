"""
Delta Migration API

Simple API wrapper around rsync for delta copy between folders.
"""

import logging
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

# Logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('delta_migration.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Delta Migration API",
    description="Rsync-based delta copy API",
    version="1.0.0"
)

# Paths
BASE_DIR = Path(__file__).resolve().parent
SOURCE_DIR = BASE_DIR / "source"
DESTINATION_DIR = BASE_DIR / "destination"


class SyncResponse(BaseModel):
    """Response from sync operation"""
    status: str
    message: str
    timestamp: str
    source_path: str
    destination_path: str
    rsync_output: str
    files_transferred: int
    warnings: Optional[list] = None


def check_rsync_available() -> bool:
    """Check if rsync is installed"""
    return shutil.which("rsync") is not None


def get_disk_space(path: Path) -> Dict[str, int]:
    """Get disk stats"""
    try:
        stat = shutil.disk_usage(path)
        return {
            "total": stat.total,
            "used": stat.used,
            "free": stat.free,
            "free_gb": round(stat.free / (1024**3), 2)
        }
    except Exception as e:
        logger.error(f"Failed to get disk space: {e}")
        return {"total": 0, "used": 0, "free": 0, "free_gb": 0}


@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": "Delta Migration API",
        "version": "1.0.0",
        "endpoints": {
            "/sync": "POST - Trigger sync",
            "/status": "GET - Check status",
            "/health": "GET - Health check",
            "/docs": "GET - API docs"
        }
    }


@app.get("/health")
async def health_check():
    """Health check"""
    checks = {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "checks": {
            "rsync_available": check_rsync_available(),
            "source_directory": SOURCE_DIR.exists(),
            "destination_directory": DESTINATION_DIR.exists(),
            "disk_space": get_disk_space(BASE_DIR)
        }
    }

    if not checks["checks"]["rsync_available"]:
        checks["status"] = "unhealthy"
        checks["error"] = "rsync not installed"
    elif not checks["checks"]["source_directory"]:
        checks["status"] = "degraded"
        checks["warning"] = "source directory not found"

    return checks


@app.post("/sync", response_model=SyncResponse)
async def sync_folders():
    """Run rsync from source to destination"""
    warnings = []

    try:
        logger.info("Starting sync")

        # Basic checks
        if not check_rsync_available():
            raise HTTPException(status_code=500, detail="rsync not installed")

        if not SOURCE_DIR.exists():
            raise HTTPException(status_code=404, detail=f"Source not found: {SOURCE_DIR}")

        # Check if source is empty
        try:
            if not any(SOURCE_DIR.iterdir()):
                logger.warning("Source is empty")
                return SyncResponse(
                    status="success",
                    message="Source is empty - nothing to sync",
                    timestamp=datetime.now().isoformat(),
                    source_path=str(SOURCE_DIR),
                    destination_path=str(DESTINATION_DIR),
                    rsync_output="",
                    files_transferred=0,
                    warnings=["Source directory is empty"]
                )
        except Exception as e:
            logger.warning(f"Could not check source: {e}")

        # Create destination
        DESTINATION_DIR.mkdir(parents=True, exist_ok=True)

        # Test write permission
        try:
            test_file = DESTINATION_DIR / ".write_test"
            test_file.touch()
            test_file.unlink()
        except PermissionError:
            raise HTTPException(status_code=403, detail=f"Cannot write to destination: {DESTINATION_DIR}")
        except Exception as e:
            logger.error(f"Destination check failed: {e}")

        # Check disk space
        disk = get_disk_space(DESTINATION_DIR)
        if disk["free_gb"] < 0.5:
            raise HTTPException(
                status_code=507,
                detail=f"Low disk space: only {disk['free_gb']}GB free"
            )

        # Run rsync
        cmd = [
            "rsync", "-avh", "--progress", "--stats", "--delete",
            f"{SOURCE_DIR}/", f"{DESTINATION_DIR}/"
        ]

        logger.info(f"Running: {' '.join(cmd)}")

        result = subprocess.run(cmd, capture_output=True, text=True, check=False)

        logger.info(f"Rsync exit code: {result.returncode}")

        # Parse stderr
        stderr_lower = result.stderr.lower()

        # Handle rsync exit codes
        if result.returncode == 0:
            status = "success"
            message = "Sync completed"

        elif result.returncode == 3:
            raise HTTPException(status_code=403, detail="Permission denied")

        elif result.returncode == 11:
            if "no space left" in stderr_lower:
                raise HTTPException(status_code=507, detail="Disk full")
            raise HTTPException(status_code=507, detail="Disk I/O error")

        elif result.returncode == 12:
            raise HTTPException(status_code=500, detail="Rsync protocol error")

        elif result.returncode == 20:
            raise HTTPException(status_code=500, detail="Transfer interrupted")

        elif result.returncode == 22:
            raise HTTPException(status_code=500, detail="Out of memory")

        elif result.returncode == 23:
            status = "warning"
            message = "Partial transfer - some files failed"
            warnings.append("Some files had errors")
            logger.warning(f"Partial transfer: {result.stderr}")

        elif result.returncode == 24:
            status = "warning"
            message = "Files vanished during sync"
            warnings.append("Some files were deleted during sync")
            logger.warning(f"Vanished files: {result.stderr}")

        else:
            # Check stderr for hints
            if "permission denied" in stderr_lower:
                raise HTTPException(status_code=403, detail="Permission denied")
            elif "connection" in stderr_lower:
                raise HTTPException(status_code=503, detail="Connection error")

            error_msg = f"Rsync failed with code {result.returncode}"
            logger.error(f"{error_msg}: {result.stderr}")
            raise HTTPException(status_code=500, detail=error_msg)

        # Parse output
        output = result.stdout + result.stderr
        files_transferred = 0

        for line in output.split('\n'):
            if 'Number of regular files transferred:' in line:
                try:
                    files_transferred = int(line.split(':')[1].strip())
                except (IndexError, ValueError):
                    pass

        logger.info(f"Transferred {files_transferred} files")

        return SyncResponse(
            status=status,
            message=message,
            timestamp=datetime.now().isoformat(),
            source_path=str(SOURCE_DIR),
            destination_path=str(DESTINATION_DIR),
            rsync_output=output,
            files_transferred=files_transferred,
            warnings=warnings if warnings else None
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Sync failed")
        raise HTTPException(status_code=500, detail=f"Sync error: {str(e)}")


@app.get("/status")
async def get_status():
    """Get folder stats"""
    try:
        def count_files(directory: Path) -> Dict[str, Any]:
            if not directory.exists():
                return {"exists": False, "files": 0, "folders": 0, "total_size": 0, "total_size_mb": 0}

            files = folders = total_size = 0

            try:
                for item in directory.rglob('*'):
                    try:
                        if item.is_file():
                            files += 1
                            total_size += item.stat().st_size
                        elif item.is_dir():
                            folders += 1
                    except (PermissionError, OSError):
                        continue
            except Exception as e:
                logger.error(f"Error scanning {directory}: {e}")

            return {
                "exists": True,
                "files": files,
                "folders": folders,
                "total_size": total_size,
                "total_size_mb": round(total_size / (1024 * 1024), 2)
            }

        source_info = count_files(SOURCE_DIR)
        destination_info = count_files(DESTINATION_DIR)
        disk_space = get_disk_space(BASE_DIR)

        return {
            "source": {"path": str(SOURCE_DIR), **source_info},
            "destination": {"path": str(DESTINATION_DIR), **destination_info},
            "disk_space": disk_space,
            "rsync_available": check_rsync_available(),
            "timestamp": datetime.now().isoformat()
        }

    except Exception as e:
        logger.exception("Status check failed")
        raise HTTPException(status_code=500, detail=f"Status error: {str(e)}")


if __name__ == "__main__":
    import uvicorn

    logger.info("Starting server")

    if not check_rsync_available():
        logger.warning("WARNING: rsync not installed")

    uvicorn.run(app, host="0.0.0.0", port=8000)
