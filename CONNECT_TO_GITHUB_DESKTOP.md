# Connect to GitHub Desktop

## Your local repository is ready ✓

## Steps to Connect in GitHub Desktop:

### Method 1: Add Existing Repository (Recommended)

1. **Open GitHub Desktop**
2. **Click:** `File → Add Local Repository...` (or `Repository → Add Local Repository...`)
3. **Navigate to:** `/Users/jshicks3/Microsoft Expenses`
4. **Click:** "Add Repository"
5. **If GitHub Desktop asks about the remote:**
   - Click "Publish repository" or "Set up repository"
   - It will detect there's no remote configured
6. **To connect to existing GitHub repo:**
   - Click the repository name at the top
   - Click "Repository Settings" (or right-click → Repository Settings)
   - Click "Remote" tab
   - Enter your GitHub repository URL:
     - Format: `https://github.com/YOUR_USERNAME/REPO_NAME.git`
     - Or: `git@github.com:YOUR_USERNAME/REPO_NAME.git`
   - Click "Save"
7. **Push your commits:**
   - Click "Publish branch" or "Push origin" button
   - Or: `Repository → Push` (or press `Cmd+Shift+P`)

### Method 2: Clone and Copy Files

If Method 1 doesn't work:

1. **Clone your existing GitHub repo:**
   ```bash
   cd ~/Desktop  # or wherever you want
   git clone https://github.com/YOUR_USERNAME/REPO_NAME.git
   ```

2. **Copy your files:**
   ```bash
   cp -r "/Users/jshicks3/Microsoft Expenses"/* ~/Desktop/REPO_NAME/
   ```

3. **Add and commit in the cloned repo:**
   ```bash
   cd ~/Desktop/REPO_NAME
   git add .
   git commit -m "Add Microsoft Cost Analytics System"
   git push
   ```

### Method 3: Command Line (Then GitHub Desktop will detect it)

1. **Find your GitHub repository URL:**
   - Go to your GitHub repo page
   - Click the green "Code" button
   - Copy the HTTPS URL

2. **Add the remote:**
   ```bash
   cd "/Users/jshicks3/Microsoft Expenses"
   git remote add origin https://github.com/YOUR_USERNAME/REPO_NAME.git
   git branch -M main  # if needed
   git push -u origin main
   ```

3. **Then open in GitHub Desktop:**
   - GitHub Desktop should auto-detect it
   - Or: `File → Add Local Repository` and select the folder

## Finding Your Repository URL:

Your GitHub repository URL looks like:
- `https://github.com/YOUR_USERNAME/REPO_NAME`
- Or: `https://github.com/YOUR_USERNAME/REPO_NAME.git`

Replace:
- `YOUR_USERNAME` = your GitHub username
- `REPO_NAME` = your repository name

## Troubleshooting:

**If GitHub Desktop says "repository not found":**
- Make sure the remote URL is correct
- Check you have access to the repository
- Try using SSH instead: `git@github.com:USERNAME/REPO.git`

**If you get authentication errors:**
- GitHub Desktop will prompt you to sign in
- Or use GitHub CLI: `gh auth login`

