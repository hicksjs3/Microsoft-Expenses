# Create GitHub Repository and Push Code

## Your Folder Name: "Microsoft Expenses"
## Recommended Repository Name: "Microsoft-Expenses" (GitHub-friendly)

## Option 1: Using GitHub Desktop (Easiest)

1. **Open GitHub Desktop**

2. **Create New Repository:**
   - Click `File → New Repository...`
   - **Name:** `Microsoft-Expenses` (or `MicrosoftExpenses`)
   - **Description:** "Microsoft Cost Analytics & Optimization System"
   - **Local Path:** `/Users/jshicks3/Microsoft Expenses`
   - **Git Ignore:** Python
   - **License:** None (or choose one)
   - **Click:** "Create Repository"

3. **If repository already exists on GitHub:**
   - After creating, click `Repository → Repository Settings...`
   - Go to "Remote" tab
   - Enter: `https://github.com/YOUR_USERNAME/Microsoft-Expenses.git`
   - Click "Save"

4. **Publish/Push:**
   - Click "Publish repository" button (top right)
   - Choose visibility (Public/Private)
   - Click "Publish Repository"

## Option 2: Using GitHub Website + Command Line

### Step 1: Create Repository on GitHub

1. Go to: https://github.com/new
2. **Repository name:** `Microsoft-Expenses`
3. **Description:** "Microsoft Cost Analytics & Optimization System"
4. Choose **Public** or **Private**
5. **DO NOT** check "Initialize with README" (you already have code)
6. Click **"Create repository"**

### Step 2: Connect and Push from Command Line

Run these commands:

```bash
cd "/Users/jshicks3/Microsoft Expenses"

# Add the remote (replace YOUR_USERNAME with your GitHub username)
git remote add origin https://github.com/YOUR_USERNAME/Microsoft-Expenses.git

# Rename branch to main (GitHub default)
git branch -M main

# Push your code
git push -u origin main
```

## Option 3: Using GitHub CLI (if installed)

```bash
cd "/Users/jshicks3/Microsoft Expenses"

# Create repo and push in one command
gh repo create Microsoft-Expenses --public --source=. --remote=origin --push
```

## After Pushing:

Your repository will be at:
`https://github.com/YOUR_USERNAME/Microsoft-Expenses`

## Note About Folder Name:

- Your folder: `Microsoft Expenses` (with space)
- GitHub repo: `Microsoft-Expenses` (with hyphen) ✅ Recommended
- Or: `MicrosoftExpenses` (no space/hyphen)

GitHub allows spaces in repo names, but hyphens are more URL-friendly.

