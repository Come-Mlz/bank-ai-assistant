import streamlit as st

# ==========================================
# 1. INITIAL DATA (The Template)
# ==========================================
initial_db = {
    "Jean Dupont": {
        "accounts": {
            "checking": {"balance": 1250.50, "iban": "FR76...001"},
            "savings": {"balance": 5000.00, "iban": "FR76...002"}
        },
        "transactions": [
            {"date": "2026-04-01", "amount": -45.20, "label": "Grocery Store", "category": "food"},
            {"date": "2026-04-02", "amount": -12.00, "label": "Netflix", "category": "leisure"}
        ],
        "limits": {"payment": 3000, "withdrawal": 500}
    },
    "Alice Martin": {
        "accounts": {"checking": {"balance": 8400.00, "iban": "FR76...003"}},
        "transactions": [{"date": "2026-04-02", "amount": -2000.00, "label": "Rent", "category": "housing"}],
        "limits": {"payment": 5000, "withdrawal": 1000}
    }
}

# ==========================================
# 2. STATE HELPER
# ==========================================
def get_db():
    """Ensures the database is initialized in session_state and returns it."""
    if "db" not in st.session_state:
        st.session_state.db = initial_db
    return st.session_state.db

# ==========================================
# 3. BANKING TOOLS
# ==========================================

def get_banking_data(user_id, data_type, sub_filter=None):
    """Retrieves specific data for a user (balances, transactions, or limits)."""
    db = get_db()
    user = db.get(user_id)
    
    if not user:
        return "User not found."

    if data_type == "accounts":
        return user["accounts"]
    
    if data_type == "transactions":
        if sub_filter:
            # Filter transactions by category if a filter is provided
            return [t for t in user["transactions"] if sub_filter.lower() in t["category"].lower()]
        return user["transactions"][-5:] # Return last 5 transactions by default
    
    if data_type == "limits":
        return user["limits"]
        
    return "Data not available"

def execute_transfer(sender_name, recipient_name, amount):
    """Executes a fund transfer and updates both users' histories."""
    db = get_db()
    sender = db.get(sender_name)
    
    # Robust recipient matching (case-insensitive and trimmed)
    recipient_key = next((k for k in db if k.lower() == recipient_name.lower().strip()), None)

    if not recipient_key:
        return {"status": "error", "message": f"Recipient '{recipient_name}' not found in contacts."}

    if sender["accounts"]["checking"]["balance"] < amount:
        return {"status": "error", "message": "Insufficient balance in checking account."}

    # Technical Execution: Update balances
    sender["accounts"]["checking"]["balance"] -= amount
    db[recipient_key]["accounts"]["checking"]["balance"] += amount
    
    # Transaction History Updates
    current_date = "2026-04-07"
    
    sender["transactions"].append({
        "date": current_date, 
        "amount": -amount, 
        "label": f"Transfer to {recipient_key}", 
        "category": "transfer"
    })
    db[recipient_key]["transactions"].append({
        "date": current_date, 
        "amount": amount, 
        "label": f"Transfer from {sender_name}", 
        "category": "transfer"
    })

    return {"status": "success", "message": f"Transfer of {amount}€ to {recipient_key} completed successfully."}

def request_card_block(action_type, details):
    """Flags a card block request for advisor manual validation."""
    pending_request = {
        "status": "pending_validation",
        "action": action_type,
        "details": details,
        "message": "This request has been logged and is awaiting advisor approval."
    }
    
    if "pending_actions" not in st.session_state:
        st.session_state.pending_actions = []
    
    st.session_state.pending_actions.append(pending_request)
    return pending_request