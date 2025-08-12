# Gitproject

This repository contains a demo project integrating IBM WatsonX and GitHub APIs with a Flask frontend.

## Features
- Chat UI with persistent history
- IBM WatsonX API integration
- Secure handling of API keys and tokens using environment variables
- Example test scripts for WatsonX deployment

## Setup
1. Clone the repository:
   ```bash
   git clone https://github.com/rohitkumar-160/Gitproject.git
   cd Gitproject
   ```
2. Create a `.env` file in the root directory and add your secrets:
   ```
   WATSONX_API_KEY=your_actual_api_key
   IBM_GITHUB_TOKEN=your_actual_github_token
   WATSONX_DEPLOYMENT_ID=your_actual_deployment_id
   ```
3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Run the Flask app:s
   ```bash
   python app.py
   ```

## Security
- Sensitive data (API keys, tokens) are loaded from environment variables and not committed to git.
- `.env` and other secret files are excluded via `.gitignore`.

## License
MIT
