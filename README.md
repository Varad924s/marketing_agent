
# MarketMind — Agentic AI Marketing Assistant

An AI-powered multi-agent marketing assistant designed to transform business data into actionable insights, marketing strategies, and creative content through intelligent workflow orchestration.

## Overview

MarketMind combines data analytics, artificial intelligence, and automation to assist businesses with data-driven marketing decisions.

The system uses specialised AI agents coordinated by a central Manager Agent to dynamically plan and execute workflows based on user objectives.

## Key Features

- CSV-based business data analysis
- Business insights and performance analysis
- AI-powered marketing strategy generation
- Competitor research
- Social media content generation
- Dynamic workflow planning and execution
- Proactive and context-aware suggestions
- Persistent agent memory and user feedback
- Human-in-the-loop approval workflows
- Real-time progress updates through WebSockets
- Hybrid cloud and local LLM integration
- Mastodon API integration

## Agent Architecture

| Agent | Responsibility |
|---|---|
| Manager Agent | Coordinates agents and manages workflows |
| Data Analyst Agent | Analyses datasets and extracts business insights |
| Creative Strategist Agent | Generates marketing strategies and content |
| Google Ads Specialist Agent | Performs market and competitor research |
| Action Agent | Handles content publishing workflows |
| Mastodon Agent | Analyses social media engagement |
| Proactive Agent | Provides contextual recommendations |

## System Workflow

    User Goal / CSV Dataset
              |
              v
         Manager Agent
              |
              v
      Intelligent Planner
              |
              v
     Specialised AI Agents
              |
              v
    Analysis and Recommendations
              |
              v
       Human Review / Approval
              |
              v
        Action or Execution

The system dynamically selects agents based on user intent instead of relying exclusively on a fixed workflow.

## Technology Stack

| Component | Technology |
|---|---|
| Programming Language | Python |
| Backend | Flask |
| Real-Time Communication | Flask-SocketIO |
| Data Analysis | Pandas |
| Cloud LLM | Google Gemini |
| Local LLM | Ollama / Mistral |
| Database and Memory | SQLite |
| Frontend | HTML, CSS, JavaScript |
| External Integrations | Search API, Mastodon API |
| Configuration | python-dotenv |

## Project Structure

    agentic_ai/
    ├── agents/
    ├── brain/
    ├── config/
    ├── data/
    ├── memory/
    ├── static/
    ├── templates/
    ├── tests/
    ├── .env.example
    ├── .gitignore
    ├── app.py
    ├── requirements.txt
    └── README.md

## Configuration

The project uses environment variables to manage API credentials and application configuration.

The `.env.example` file provides a reference for the required environment variables.

Actual API keys, authentication tokens, local databases, and browser session data are excluded from version control.

## Project Status

Academic engineering project demonstrating practical applications of Agentic AI, multi-agent coordination, business analytics, and intelligent automation.

The application is intended for local development and demonstration purposes.

## Future Improvements

- Improved agent reliability and error handling
- Comprehensive automated testing
- Enhanced memory and context management
- Secure and officially authorised social media integrations
- Improved data visualisation
- Production-ready deployment and monitoring

## Responsible Use

Generated marketing content should be reviewed by users before publication.

External platform integrations must comply with their respective API policies, rate limits, privacy requirements, and terms of service.

## Contributors

Developed collaboratively as an undergraduate engineering project at Vishwakarma Institute of Technology, Pune.
