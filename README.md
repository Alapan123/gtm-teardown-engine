# GTM Tear-Down Engine

A source-aware Streamlit prototype that analyzes a company's public website and generates a structured GTM report through Gemini.

## Run locally

1. Install Python 3.10 or newer.
2. Install dependencies: `pip install -r requirements.txt`
3. Start the app: `streamlit run app.py`
4. Provide your own Gemini API key in the sidebar when using the app.

The app does not store the key. The provided website text is sent to Gemini for analysis. Competitor research and web search are not included in this first version; unknown claims are labeled as evidence gaps.

## Deploy

Push `app.py` and `requirements.txt` to a GitHub repository and deploy it with Streamlit Community Cloud. Leave API secrets out of the repository; users should enter their own key.
