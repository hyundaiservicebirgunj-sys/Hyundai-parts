#!/data/data/com.termux/files/usr/bin/bash

# Stage all changes
git add .

# Commit with a message including current date and time
git commit -m "Update: $(date '+%Y-%m-%d %H:%M:%S')"

# Push using your GitHub username and PAT
git push https://YOUR_USERNAME:YOUR_PAT@github.com/YOUR_USERNAME/hyundaiservicebirgunj-sys.git main
