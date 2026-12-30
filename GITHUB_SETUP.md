# GitHub setup

Extract the ZIP and upload the contents of AgroMind-AI-GitHub to a new repository. Include the hidden .github and .gitignore files.

## Run locally

Install Python 3.12 and Node.js 22, then run from the project root on macOS or Linux.

```bash
chmod +x start.sh stop.sh health_check.sh
./start.sh
```

The app opens at http://127.0.0.1:5174/ and the API at http://127.0.0.1:8001/docs. Installation requires internet access and may take several minutes. See RUNTIME_SETUP_GUIDE.md for manual setup and tests.

## GitHub Actions

The included workflow runs backend migrations and tests and builds the frontend on pushes and pull requests targeting main or master. Check the Actions tab after uploading. Large datasets, local databases, uploaded reports, installed dependencies and local environment files are excluded. Dataset acquisition instructions are in DATASET_GUIDE.md. Copy .env.example to .env for local configuration.
