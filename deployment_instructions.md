# Deployment Instructions for Zyphron Inc Landing Page

## Prerequisites
- SSH access to Ubuntu server at 52.7.107.174
- SSH key at `/Users/abdulali/sphere2025.pem`
- Docker and Docker Compose installed on the Ubuntu server

## Deployment Steps

1. **Connect to your Ubuntu server:**
   ```bash
   ssh -i /Users/abdulali/sphere2025.pem ubuntu@52.7.107.174
   ```

2. **On the Ubuntu server, clone the repository:**
   ```bash
   git clone https://github.com/abdure100/mcp_server_integration.git
   cd mcp_server_integration
   ```

3. **Ensure Docker and Docker Compose are installed:**
   ```bash
   sudo apt update
   sudo apt install -y docker.io docker-compose
   ```

4. **Run the deployment:**
   ```bash
   docker-compose -f docker/docker-compose.yml up -d
   ```

5. **Verify the deployment:**
   ```bash
   docker ps
   ```

## Alternative: Direct deployment from your local machine

If you prefer to deploy directly from your local machine, you can run:
```bash
ssh -i /Users/abdulali/sphere2025.pem ubuntu@52.7.107.174 "cd mcp_server_integration && docker-compose -f docker/docker-compose.yml up -d"
```

## Troubleshooting

If you encounter any issues:
1. Check if the Docker containers are running: `docker ps`
2. View logs for any errors: `docker logs [container-name]`
3. Ensure the Docker Compose file is properly configured
4. Make sure all required environment variables are set on the server