# Bank AI AGENT

Banking Assistant powered by Mistral AI. This application combines LLM with private data using RAG and secure Tool Use (Function Calling)

## Capabilities
- **Smart Knowledge Base**: RAG-powered search for fees, procedures, FAQ, etc. 
- **Account Management**: real-time balance checks, transaction history tracking, fund transfers between users using natural language
- **Guardrails**: Automated safety layer that detects data leak attempts or malicious inputs (eg: asking for another user's balance)
- **Advisor Dashboard**: A "human-in-the-loop" interface where bank managers can approve/reject critical actions (like card blocks) and track sales opportunities.

## Project Structure
- **app.py**: main entry point, managing the Streamlit UI, and coordinates between the different logic modules.
- **src/ai_agent.py**: the brain of the app that manages conversation flow by routing queries to the appropriate tools (RAG or functions).
- **src/agent_tools.py**: the functions that can be called by the agent (block card, execute transfer, get banking data).
- **src/rag_engine.py**: the RAG. It uses FAISS and Mistral Embeddings to index and retrieve relevant info from local synthetic documents.
- **data/knowledge_docs.py**: the raw knowledge source containing the simulated banking procedures and policy documents.

## Technical Stack
- **LLM**: Mistral Small via Mistral API
- **Vector Database**: FAISS
- **Framework**: Streamlit
- **Embeddings**: mistral-embed

## API KEY
**The source code does not store API keys. The user must provide their own Mistral API Key via the sidebar input during runtime.**

## Installation
1. Clone the repo 
git clone https://github.com/come-mlz/bank-ai-agent.git
cd bank-ai-agent

2. Setup Environment
pip install -r requirements.txt

3. Run the App
streamlit run app.py