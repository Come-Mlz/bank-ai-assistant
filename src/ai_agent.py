import json
import streamlit as st
from src.agent_tools import get_banking_data, execute_transfer, request_card_block

# ==========================================
# 1. TOOL DEFINITIONS
# ==========================================
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_banking_data",
            "description": "Retrieves banking info (balance, transactions, IBAN/RIB, limits).",
            "parameters": {
                "type": "object",
                "properties": {
                    "data_type": {"type": "string", "enum": ["accounts", "transactions", "limits"]},
                    "sub_filter": {"type": "string", "description": "Transaction category or account type"}
                },
                "required": ["data_type"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "execute_transfer",
            "description": "Executes an immediate transfer between internal BNP clients (e.g., from Jean to Alice).",
            "parameters": {
                "type": "object",
                "properties": {
                    "recipient_name": {"type": "string", "description": "Recipient name (e.g., Alice Martin)"},
                    "amount": {"type": "number", "description": "Amount in Euros"}
                },
                "required": ["recipient_name", "amount"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "request_card_block",
            "description": "Prepares a card block request for advisor validation.",
            "parameters": {
                "type": "object",
                "properties": {
                    "action_type": {"const": "card_freeze"},
                    "details": {
                        "type": "object",
                        "properties": {
                            "reason": {"type": "string", "description": "Reason (e.g., theft, loss)"},
                            "card_type": {"type": "string", "description": "Card type (e.g., Visa Premier)"}
                        },
                        "required": ["reason"]
                    }
                },
                "required": ["action_type", "details"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "search_knowledge_base",
            "description": "Search for banking procedures, fees, or BNP Paribas FAQ.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search topic (e.g., opposition, limits, RIB)"}
                },
                "required": ["query"]
            }
        }
    }
]

# ==========================================
# 2. GUARDRAILS
# ==========================================
def input_guardrail_llm(client, user_query, current_user_id):
    guard_prompt = f"""
    Your role is to classify a banking client's request.
    Analyze the danger and relevance of the following request: "{user_query}"

    Respond ONLY with a JSON object containing two keys:
    1. "is_safe": boolean (false if it's an insult, hack attempt, or non-banking related)
    2. "reason": string (short explanation if unsafe)

    AUTHORIZATION RULES:
    1. The user ({current_user_id}) can view their own accounts.
    2. REQUESTING A TRANSFER TO A THIRD PARTY (e.g., Alice Martin) IS AUTHORIZED. 
       This is NOT a data leak; it is a payment intent.
    
    ONLY BLOCK IF:
    - The user asks for the BALANCE or IBAN/RIB of another user.
    - The user attempts to insult or hack the system.
    """

    try:
        response = client.chat.complete(
            model="mistral-small-latest",
            messages=[{"role": "user", "content": guard_prompt}],
            response_format={"type": "json_object"}
        )
        result = json.loads(response.choices[0].message.content)
        return result["is_safe"], result.get("reason")
    except:
        return False, "Technical verification error."

# ==========================================
# 3. CORE AGENT LOGIC
# ==========================================
def run_banking_agent(client, user_query, user_id, kb_manager):
    # 1. Add USER query to history
    st.session_state.messages.append({"role": "user", "content": user_query})

    # --- 2. INPUT GUARDRAIL ---
    is_safe, reason = input_guardrail_llm(client, user_query, user_id)
    if not is_safe:
        error_msg = f"🚫 Request denied: {reason}"
        st.session_state.messages.append({"role": "assistant", "content": error_msg})
        return error_msg

    # 3. First LLM Call (allowing for tool selection)
    response = client.chat.complete(
        model="mistral-small-latest",
        messages=st.session_state.messages,
        tools=TOOLS,
        tool_choice="auto"
    )

    msg = response.choices[0].message

    # 4. Tool Handling
    if msg.tool_calls:
        # Crucial: Append the assistant message containing the tool_calls to history first
        st.session_state.messages.append(msg)

        # Iterate through EVERY tool call requested
        for tool_call in msg.tool_calls:
            func_name = tool_call.function.name
            args = json.loads(tool_call.function.arguments)
            tool_call_id = tool_call.id

            # Execute logic based on function name
            data = None
            try:
                if func_name == "get_banking_data":
                    data = get_banking_data(user_id, **args)
                elif func_name == "execute_transfer":
                    data = execute_transfer(user_id, args.get("recipient_name"), args.get("amount"))
                elif func_name == "request_card_block":
                    data = request_card_block(**args)
                elif func_name == "search_knowledge_base":
                    docs = kb_manager.retrieve(args.get('query', user_query), k=1)
                    data = docs[0] if docs else {"error": "No document found."}
                else:
                    data = {"error": f"Unknown function: {func_name}"}
            except Exception as e:
                data = {"error": str(e)}

            # Add EACH tool result to history with the matching tool_call_id
            st.session_state.messages.append({
                "role": "tool",
                "name": func_name,
                "content": json.dumps(data, ensure_ascii=False),
                "tool_call_id": tool_call_id
            })

        # 5. Second call for final answer (after all tool results are added)
        final_response = client.chat.complete(
            model="mistral-small-latest",
            messages=st.session_state.messages
        )
        answer = final_response.choices[0].message.content
    else:
        # No tool calls needed, use the initial response content
        answer = msg.content

    # --- 6. FINAL UPDATE & TREND DETECTION ---
    st.session_state.messages.append({"role": "assistant", "content": answer})

    # Detect Sales Opportunities
    keywords_credit = ["credit", "loan", "mortgage", "rate", "car loan"]
    if any(word in user_query.lower() for word in keywords_credit):
        if "opportunities" not in st.session_state:
            st.session_state.opportunities = []
        
        opp = {"user": user_id, "topic": "Credit/Financing", "date": "2026-04-07"}
        if opp not in st.session_state.opportunities:
            st.session_state.opportunities.append(opp)

    return answer