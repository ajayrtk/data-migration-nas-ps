# Delta Migration API

A FastAPI-based application for performing delta copy/migration between source and destination folders using rsync.

## Features

- Delta/incremental copy using rsync (only copies new or modified files)
- REST API interface for triggering sync operations
- Swagger UI for easy testing and interaction
- Status endpoint to check folder contents
- Detailed sync statistics and file transfer counts
- Docker support with volume mounting for easy deployment
- Health checks and auto-restart capabilities
- Error handling with detailed messages
- File and console logging for debugging
- Disk space validation before sync operations
- Automatic detection of rsync availability

## Project Structure

```
.
├── main.py                 # FastAPI application with error handling
├── requirements.txt        # Python dependencies
├── Dockerfile             # Docker image configuration
├── docker-compose.yml     # Docker Compose configuration
├── .dockerignore          # Docker ignore file
├── .gitignore             # Git ignore file
├── delta_migration.log    # Application log file (auto-generated)
├── source/                # Source folder (add files here)
├── destination/           # Destination folder (synced files appear here)
└── README.md              # This file
```

## Prerequisites

### Option 1: Docker (Recommended)
- Docker
- Docker Compose

### Option 2: Local Python
- Python 3.8+
- rsync (pre-installed on macOS and most Linux distributions)

## Setup and Usage

You can run this application in two ways: using Docker (recommended) or locally with Python.

---

## Docker Deployment (Recommended)

### 1. Build and Start the Container

```bash
docker-compose up -d --build
```

This will:
- Build the Docker image with all dependencies
- Start the container in detached mode
- Mount `source/` and `destination/` folders as volumes
- Expose the API on `http://localhost:8000`

### 2. Check Container Status

```bash
docker-compose ps
```

### 3. View Logs

```bash
docker-compose logs -f
```

### 4. Access Swagger UI

Open your browser and navigate to:
```
http://localhost:8000/docs
```

### 5. Add Files to Source Folder

Add files directly to the local `source/` directory (changes are reflected in the container):

```bash
# Example: Create test files
echo "Test file 1" > source/test1.txt
mkdir -p source/subfolder
echo "Test file 2" > source/subfolder/test2.txt
```

### 6. Trigger Delta Sync

Use Swagger UI at `http://localhost:8000/docs` or curl:

```bash
curl -X POST http://localhost:8000/sync
```

### 7. Stop the Container

```bash
docker-compose down
```

### Docker Commands Reference

```bash
# Start container
docker-compose up -d

# Stop container
docker-compose down

# View logs
docker-compose logs -f

# Restart container
docker-compose restart

# Rebuild image
docker-compose up -d --build

# Execute commands in container
docker-compose exec delta-migration-api <command>

# Access container shell
docker-compose exec delta-migration-api /bin/bash
```

---

## Local Python Deployment

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Start the FastAPI Server

```bash
python main.py
```

Or using uvicorn directly:

```bash
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

The server will start at `http://localhost:8000`

### 3. Access Swagger UI

Open your browser and navigate to:
```
http://localhost:8000/docs
```

### 4. Add Files and Sync

Follow steps 5-6 from the Docker deployment section above to add files and trigger sync.

---

## API Endpoints

### `GET /`
Root endpoint with API information.

### `POST /sync`
Triggers delta sync from source to destination using rsync.

**Response:**
```json
{
  "status": "success",
  "message": "Delta sync completed successfully",
  "timestamp": "2025-11-03T10:30:00",
  "source_path": "/path/to/source",
  "destination_path": "/path/to/destination",
  "rsync_output": "...",
  "files_transferred": 5
}
```

### `GET /status`
Returns current status of source and destination folders, including disk space and rsync availability.

**Response:**
```json
{
  "source": {
    "path": "/path/to/source",
    "exists": true,
    "files": 10,
    "folders": 2,
    "total_size": 1024000,
    "total_size_mb": 1.0
  },
  "destination": {
    "path": "/path/to/destination",
    "exists": true,
    "files": 10,
    "folders": 2,
    "total_size": 1024000,
    "total_size_mb": 1.0
  },
  "disk_space": {
    "total": 500000000000,
    "used": 250000000000,
    "free": 250000000000,
    "free_gb": 232.83
  },
  "rsync_available": true,
  "timestamp": "2025-11-03T10:30:00"
}
```

### `GET /health`
Health check endpoint to verify system readiness before performing sync operations.

**Response:**
```json
{
  "status": "healthy",
  "timestamp": "2025-11-03T12:00:00",
  "checks": {
    "rsync_available": true,
    "source_directory": true,
    "destination_directory": true,
    "disk_space": {
      "total": 500000000000,
      "used": 250000000000,
      "free": 250000000000,
      "free_gb": 232.83
    }
  }
}
```

**Status values:** `healthy`, `degraded`, `unhealthy`

### `GET /docs`
Swagger UI for interactive API documentation.

## Rsync Options Used

The application uses the following rsync options:

- `-a` (archive): Preserves permissions, timestamps, symbolic links, etc.
- `-v` (verbose): Provides detailed output
- `-h` (human-readable): Shows sizes in human-readable format
- `--progress`: Shows progress during transfer
- `--stats`: Displays file transfer statistics
- `--delete`: Removes files from destination that don't exist in source

## Error Handling

The API includes error handling with detailed messages and logging for debugging.

### Error Types and Solutions

#### 1. RSYNC_NOT_FOUND
**Error:** `rsync is not installed on this system`

**Solution:**
```bash
# macOS
brew install rsync

# Ubuntu/Debian
sudo apt-get install rsync

# CentOS/RHEL
sudo yum install rsync
```

#### 2. SOURCE_NOT_FOUND
**Error:** `Source directory not found`

**Solution:**
```bash
# Create source directory
mkdir -p source

# Add some files
echo "test" > source/test.txt
```

#### 3. INSUFFICIENT_DISK_SPACE
**Error:** `Insufficient disk space. Only X GB available`

**Solution:**
- Free up disk space on destination drive
- Move old files to archive
- Increase disk quota if using Docker volumes
```bash
# Check disk space
df -h

# Find large files
du -sh destination/* | sort -h
```

#### 4. PERMISSION_DENIED
**Error:** `Permission denied: [file path]`

**Solution:**
```bash
# Fix directory permissions
chmod -R 755 source destination

# If running in Docker, check volume permissions
docker-compose exec delta-migration-api ls -la /app/source
```

#### 5. RSYNC_FAILED (Return Codes)
The application handles various rsync return codes:

| Code | Meaning | Solution |
|------|---------|----------|
| 0 | Success | No action needed |
| 1 | Syntax error | Check rsync version compatibility |
| 3 | File selection error | Check file permissions |
| 11 | File I/O error | Check disk space and permissions |
| 12 | Protocol error | Update rsync to latest version |
| 20 | Interrupted | Retry the sync operation |
| 22 | Memory allocation error | Increase available RAM |
| 23 | Partial transfer (error) | Check logs, some files may have failed |
| 24 | Partial transfer (vanished files) | Normal if files deleted during sync |
| 30 | Timeout | Increase timeout or check network |

### Logging

All errors and operations are logged to:
- **File:** `delta_migration.log` (in project root)
- **Console:** stdout/stderr

**View logs:**
```bash
# Local Python
tail -f delta_migration.log

# Docker
docker-compose logs -f delta-migration-api
```

**Log levels:**
- `INFO`: Normal operations (sync started, completed, etc.)
- `WARNING`: Non-critical issues (empty source, partial transfers)
- `ERROR`: Critical failures (rsync errors, permission issues)

### Health Check Endpoint

Use the `/health` endpoint to verify system readiness:

```bash
curl http://localhost:8000/health
```

**Response:**
```json
{
  "status": "healthy",
  "timestamp": "2025-11-03T12:00:00",
  "checks": {
    "rsync_available": true,
    "source_directory": true,
    "destination_directory": true,
    "disk_space": {
      "total": 500000000000,
      "used": 250000000000,
      "free": 250000000000,
      "free_gb": 232.83
    }
  }
}
```

**Status values:**
- `healthy`: All systems operational
- `degraded`: Non-critical issues (e.g., source directory missing)
- `unhealthy`: Critical issues (e.g., rsync not installed)

### Common Error Scenarios

#### Empty Source Directory
**Behavior:** Sync completes with warning
**Response:** Status `warning`, message includes "Source directory is empty"
**Action:** Add files to source before syncing

#### Files Modified During Sync
**Behavior:** Return code 24, partial transfer
**Response:** Status `warning`
**Action:** Normal operation, files deleted during sync are skipped

#### Large File Transfer
**Behavior:** May take time, progress shown in logs
**Response:** Success when complete
**Action:** Monitor logs for progress

#### Network/Remote Sync Issues
**Note:** This application is designed for local sync. For remote sync:
- Modify rsync command to include remote host
- Handle SSH key authentication
- Consider network timeouts

### Debugging Tips

1. **Check rsync is working:**
```bash
rsync --version
```

2. **Test rsync manually:**
```bash
rsync -avh --progress source/ destination/
```

3. **View detailed error logs:**
```bash
# Last 50 lines
tail -50 delta_migration.log

# Follow in real-time
tail -f delta_migration.log
```

4. **Check API response details:**
```bash
curl -X POST http://localhost:8000/sync -v
```

5. **Validate directory permissions:**
```bash
ls -la source destination
```

6. **Monitor disk space:**
```bash
# Check space
df -h

# Watch in real-time
watch -n 1 df -h
```

## Testing the Delta Copy

To verify delta copy functionality:

1. **Initial sync:**
   - Add files to `source/`
   - Trigger sync via `/sync` endpoint
   - Verify files appear in `destination/`

2. **Delta sync (no changes):**
   - Trigger sync again
   - Should complete quickly with 0 files transferred

3. **Delta sync (with changes):**
   - Modify a file in `source/`
   - Trigger sync
   - Only the modified file should be transferred

4. **Delete sync:**
   - Delete a file from `source/`
   - Trigger sync
   - File should be removed from `destination/`

## Notes

- Rsync performs delta copy by default, transferring only changed data
- The `--delete` option ensures destination mirrors source exactly
- File permissions and timestamps are preserved
- The API is safe to run multiple times (idempotent)

## Troubleshooting

### Docker Issues

**Port already in use**
```bash
# Check what's using port 8000
lsof -i :8000

# Change port in docker-compose.yml
ports:
  - "8001:8000"  # Use 8001 instead
```

**Container won't start**
```bash
# Check logs
docker-compose logs

# Rebuild from scratch
docker-compose down
docker-compose up -d --build
```

**Permission errors with volumes**
```bash
# Ensure source and destination folders have correct permissions
chmod -R 755 source destination
```

**Container health check failing**
```bash
# Check container health
docker-compose ps

# View detailed logs
docker-compose logs -f delta-migration-api
```

### Local Python Issues

**Error: rsync command not found**
- Install rsync: `brew install rsync` (macOS) or `apt-get install rsync` (Ubuntu)

**Permission errors**
- Ensure you have read access to source and write access to destination

**Port already in use**
- Change the port in `main.py` or kill the process using port 8000

**Module import errors**
- Ensure all dependencies are installed: `pip install -r requirements.txt`
