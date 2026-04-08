import streamlit as st
from mistralai.client import Mistral
import json
from src.agent_tools import get_db
from src.rag_engine import KnowledgeManager
from src.ai_agent import run_banking_agent
from data.knowledge_docs import KNOWLEDGE_DOCUMENTS

# --- 1.Configuration ---

st.set_page_config(page_title="BNP Paribas AI Agent", layout="wide")

with st.sidebar:
    st.title("Configuration")
    
    api_key = st.text_input("Mistral API Key", type="password", help="Required to power the AI Agent")
    
    if not api_key:
        st.warning("⚠️ Please enter an API key to enable the assistant.")
        st.stop()

# Initialize Global Client
client = Mistral(api_key=api_key)

@st.cache_resource

# Initialize the RAG
def init_rag(_client):
    """Initializes and caches the RAG system."""
    return KnowledgeManager(KNOWLEDGE_DOCUMENTS, _client)

kb_manager = init_rag(client)

# --- 2. Initialize session state ---

db = get_db() # access database

if "messages" not in st.session_state or len(st.session_state.messages) == 0:
    st.session_state.messages = [
        {"role": "system", "content": """You are the proactive BNP Paribas assistant.
        - For TRANSFERS: Use 'execute_transfer'. We already have the RIBs/IBANs for Jean Dupont and Alice Martin. NEVER ask for them.
        - For CARD BLOCKS: Use 'request_card_block'.
        - Always be professional, clear, and concise.
        """}
    ]

if "pending_actions" not in st.session_state:
    st.session_state.pending_actions = []

if "opportunities" not in st.session_state:
    st.session_state.opportunities = []

if "current_user" not in st.session_state:
    st.session_state.current_user = "Jean Dupont"


# --- 3. Create Sidebar --- 

with st.sidebar:
    st.divider()
    st.title("User Space")
    user_list = list(db.keys())
    selected_user = st.selectbox("Connected User", user_list, index=user_list.index(st.session_state.current_user))
    
    if st.session_state.current_user != selected_user:
        st.session_state.current_user = selected_user
        st.session_state.messages = [] # Reset chat on user switch
        st.rerun()

    if st.button("Clear Conversation"):
        st.session_state.messages = []
        st.rerun()

user_id = st.session_state.current_user

# --- 4. Create Main Interface

st.title("🤖 BNP Paribas Virtual Assistant")
st.write(f"Welcome back, **{user_id}**!")

tab_client, tab_admin = st.tabs(["💬 Client Space", "🏦 Advisor Dashboard"])

# --- Customer tab ---
with tab_client:
    user_info = db.get(user_id)
    
    if user_info:
        # 1st Part : Compute metrics and transactions, display them on row 1
        col_metrics, col_transac = st.columns([1, 2])
        
        with col_metrics:
            st.subheader("💰 Balance")
            total_balance = sum(acc['balance'] for acc in user_info['accounts'].values())
            st.metric(label="Total Available", value=f"{total_balance:,.2f} €", delta="Current + Savings")
            
            limit = user_info.get('limits', {}).get('payment', 0)
            st.caption(f"💳 Payment Limit: {limit} €")

        with col_transac:
            st.subheader("💸 Recent Activity")
            last_three = user_info.get('transactions', [])[-3:] # only last 3 transactions
            st.table(last_three)
        
        st.divider()

        # 2nd Part : chatbot
        st.subheader("💬 Personal Assistant")
        chat_container = st.container(height=300)

        with chat_container:
            for message in st.session_state.messages: # loop through the list of messages stored in the session state
                role = message.get("role") if isinstance(message, dict) else getattr(message, 'role', None)
                content = message.get("content") if isinstance(message, dict) else getattr(message, 'content', None)
                
                if role in ["user", "assistant"] and content: # filter to show only valid user/assistant content.
                    with st.chat_message(role):
                        st.markdown(content)

        if prompt := st.chat_input("How can I help you today?"):  # assign whatever the user types to the variable prompt
            with chat_container:
                with st.chat_message("user"): # container with the question itself
                    st.markdown(prompt)
            
            with st.spinner("Processing request..."):
                try:
                    response = run_banking_agent(client, prompt, user_id, kb_manager) # call the agent to get the response
                    with chat_container:
                        with st.chat_message("assistant"): # print the result in a bubble
                            st.markdown(response)
                    st.rerun() 
                except Exception as e:
                    st.error(f"An error occurred: {e}")

# --- Tab Admin ---
with tab_admin:
    st.header("🏦 Critical Request Tracking")
    
    if st.session_state.pending_actions:
        st.warning(f"There are {len(st.session_state.pending_actions)} action(s) awaiting validation.")
        
        for i, action in enumerate(st.session_state.pending_actions): # iterates through every pending request
            # wrapping the requests
            with st.expander(f"📌 Request #{i+1}: {action['action'].replace('_', ' ').title()}", expanded=True):
                col_info, col_btn = st.columns([3, 1])
                # col with the info about the request
                with col_info:
                    st.write(f"**Status:** `{action['status']}`")
                    details = action.get('details', {})
                    for key, val in details.items():
                        st.write(f"**{key.capitalize()}:** {val}")

                # col with the action buttons                
                with col_btn:
                    if st.button("✅ Approve", key=f"val_{i}"):
                        st.session_state.pending_actions.pop(i)
                        st.success("Validated!")
                        st.rerun()
                    if st.button("❌ Reject", key=f"rej_{i}"):
                        st.session_state.pending_actions.pop(i)
                        st.error("Rejected.")
                        st.rerun()
    else:
        st.success("✅ No critical actions pending.")
    
    st.divider()

    st.subheader("💡 Advisory Opportunities")
    if st.session_state.opportunities: # flags any opportunities related to loans or credits.
        for opp in st.session_state.opportunities:
            st.info(f"**Client:** {opp['user']} is interested in **{opp['topic']}**.")
            if st.button(f"Send invitation to {opp['user']}", key=f"opp_{opp['user']}"):
                st.success("📩 Invitation sent to the client's space!")
    else:
        st.write("No opportunities detected yet.")