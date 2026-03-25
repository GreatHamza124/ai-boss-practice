from langchain_openai import ChatOpenAI # Import the brain (GPT-4)
from langchain_core.prompts import ChatPromptTemplate # Import the instruction templates
from langgraph.graph import StateGraph, END # Import the 'Map' and the 'Exit' sign for our graph
from typing import TypedDict # Import a way to define exactly what our 'Folder' contains
from dotenv import load_dotenv # Import a tool to load environment variables from a .env file (like our API key)
import json # Import a tool to turn Python dictionaries into text (JSON)

load_dotenv() # Load environment variables from .env file, so we can use our API key securely without hardcoding it in our code

llm = ChatOpenAI(model="gpt-4o-mini", temperature=0) # Initialize the language model (GPT-4) with a specific "temperature" for creativity; 0 means more factual and less creative

# Define the "shape" of our agent's state using TypedDict; this is like defining what fields are in our "Folder" that the agents will pass around
class AgentState(TypedDict):
    question: str # The user's question, which the agents will read and use to decide what to do
    financial_data: dict # A dictionary containing financial data like cash, accounts receivable, accounts payable, and burn rate
    runway_result: dict # A dictionary to store the results of the runway calculation
    simulation_result: dict # A dictionary to store the results of any simulations (like hiring impact)
    policy_result: dict # A dictionary to store the results of any policy analyses
    final_answer: str # A string to store the final answer that the Narrator Agent will write
    tools_used: list # A list to keep track of which tools (agents) were used during the process

# Agent 1 — Data Agent
# Reads financial data and calculates runway
def data_agent(state: AgentState) -> AgentState:
    print("Data Agent running...") # Visual confirmation in the terminal
    
    data = state["financial_data"] # Get the financial data from the state; this is the "Folder" that contains all the information the agents need to do their work
    cash = data.get("cash", 0) # Use '.get' to safely access 'cash'; if it's missing, default to 0
    ar = data.get("accounts_receivable", 0) # Get accounts receivable, default to 0 if not provided
    ap = data.get("accounts_payable", 0) # Get accounts payable, default to 0 if not provided
    burn = data.get("burn_rate", 1) # Get burn rate, default to 1 if not provided

    available = cash + ar - ap # Calculate available cash: (Current Cash + Money Coming In) - Money Going Out
    months = available / burn # Calculate months of runway: Total Cash divided by Monthly Spending
    
    risk = "safe"
    if months < 3: risk = "danger"
    elif months < 6: risk = "warning"
    
    return {
        **state, # This means "take everything that was in the original state and include it in this new dictionary"
        "runway_result": { # Update the 'runway_result' field with the new calculation results
            "runway_months": round(months, 1),
            "available_cash": available,
            "risk_level": risk,
            "calculation": f"({cash} + {ar} - {ap}) / {burn} = {round(months, 1)} months"
        },
        "tools_used": state["tools_used"] + ["calc_runway"] # Add "calc_runway" to the list of tools used
    }

# Agent 2 — Analysis Agent
# If question involves hiring, runs simulation
def analysis_agent(state: AgentState) -> AgentState:
    print("Analysis Agent running...")
    
    question = state["question"].lower() # Convert the question to lowercase to make it easier to check for keywords
    
    # Check if the question is about hiring by looking for keywords
    if any(word in question for word in ["hire", "employ", "staff", "salary"]):
        data = state["financial_data"] # Get the financial data from the state
        cash = data.get("cash", 0) # Get cash, default to 0 if not provided
        burn = data.get("burn_rate", 1)
        
        # We use the LLM here just to extract the salary number from the user's sentence because parsing numbers from text can be tricky; the LLM can help with that
        extract_prompt = ChatPromptTemplate.from_messages([
            ("system", "Extract the monthly salary amount from this question. Return only a number."),
            ("human", "{question}")
        ])
        
        salary_str = (extract_prompt | llm).invoke({"question": question}).content # Get the salary as a string from the LLM
        
        try:
            salary = float(''.join(filter(str.isdigit, salary_str))) # Try to extract a number from the string; if it fails, we'll catch it in the 'except' block
        except:
            salary = 5000  # Default if extraction fails
        
        new_burn = burn + salary
        new_runway = cash / new_burn
        
        return {
            **state,
            "simulation_result": {
                "current_runway": state["runway_result"]["runway_months"],
                "new_runway": round(new_runway, 1),
                "impact": round(new_runway - state["runway_result"]["runway_months"], 1),
                "salary_assumed": salary
            },
            "tools_used": state["tools_used"] + ["simulate_hire"]
        }
    
    return state

# Agent 3 — Policy Agent
# Checks if what's being proposed violates rules
def policy_agent(state: AgentState) -> AgentState:
    print("Policy Agent running...")
    
    runway = state["runway_result"]["runway_months"] # Get the current runway from the state; this is the "Folder" that contains all the information the agents need to do their work
    simulation = state.get("simulation_result", {}) # Get the simulation results if they exist; if not, use an empty dictionary to avoid errors
    violations = [] # Start with an empty list of "rules broken"
    
    # Check if simulation would violate policy
    if simulation and simulation.get("new_runway", 10) < 4:
        violations.append({
            "policy": "minimum_runway",
            "message": f"Action would reduce runway to {simulation['new_runway']} months, below 4 month minimum",
            "severity": "block"
        })
    
    # Check current runway
    if runway < 3:
        violations.append({
            "policy": "critical_runway",
            "message": f"Current runway critically low at {runway} months",
            "severity": "warning"
        })
    
    return {
        **state,
        "policy_result": {
            "allowed": len(violations) == 0,
            "violations": violations
        },
        "tools_used": state["tools_used"] + ["check_policy"] # Add "check_policy" to the list of tools used
    }

# Agent 4 — Narrator Agent
# Takes all results and writes a clear plain English response
def narrator_agent(state: AgentState) -> AgentState:
    print("Narrator Agent running...")
    
    prompt = ChatPromptTemplate.from_messages([ # Create a prompt template for the Narrator Agent, which includes instructions and placeholders for the question and results from the other agents
        ("system", """You are AI-BOSS, a financial advisor for small businesses.
        Write a clear, direct answer. Always show calculations.
        Cite which tools you used at the end like: [Tools used: calc_runway, simulate_hire]"""),
        ("human", """
        User question: {question}
        
        Runway calculation: {runway_result}
        Simulation result: {simulation_result}
        Policy check: {policy_result}
        
        Write a helpful response with calculations shown.
        """)
    ])
    
    response = (prompt | llm).invoke({ # Fill in the placeholders in the prompt with the actual data from the state
        "question": state["question"], # The original question from the user
        "runway_result": json.dumps(state["runway_result"]), # Convert the runway result dictionary into a JSON string so it can be included in the prompt
        "simulation_result": json.dumps(state.get("simulation_result", {})), # Convert the simulation result to JSON string; if it doesn't exist, use an empty dictionary
        "policy_result": json.dumps(state.get("policy_result", {})) # Convert the policy result to JSON string; if it doesn't exist, use an empty dictionary
    })
    
    return {
        **state, # Take everything from the original state and include it in this new dictionary
        "final_answer": response.content # The final answer is the response generated by the LLM based on the prompt we created
    }

# Build the graph
# Create a new StateGraph, which is like a flowchart that defines how the agents will work together; it takes 'AgentState' as the type of state that will be passed around
workflow = StateGraph(AgentState)

# Add nodes
workflow.add_node("data", data_agent) # Add the Data Agent as a node in the graph with the name "data"
workflow.add_node("analysis", analysis_agent) # Add the Analysis Agent as a node in the graph with the name "analysis"
workflow.add_node("policy", policy_agent) # Add the Policy Agent as a node in the graph with the name "policy"
workflow.add_node("narrator", narrator_agent) # Add the Narrator Agent as a node in the graph with the name "narrator"

# Define the flow
# Set the entry point of the graph to be the "data" node, which means the Data Agent will run first when we start the workflow
workflow.set_entry_point("data")
workflow.add_edge("data", "analysis") # After the Data Agent runs, the flow goes to the Analysis Agent
workflow.add_edge("analysis", "policy")
workflow.add_edge("policy", "narrator")
workflow.add_edge("narrator", END) # After the Narrator Agent runs, we go to 'END', which means the workflow is complete

# Compile
agent_executor = workflow.compile() # Compile the graph into an executable function that we can call with our initial state

# Test it
result = agent_executor.invoke({
    "question": "Can I hire a developer at $8,000 per month?",
    "financial_data": {
        "cash": 50000,
        "accounts_receivable": 5000,
        "accounts_payable": 3000,
        "burn_rate": 10000
    },
    "runway_result": {},
    "simulation_result": {},
    "policy_result": {},
    "final_answer": "",
    "tools_used": []
})

print("\n=== FINAL ANSWER ===")
print(result["final_answer"])
print(f"\nTools used: {result['tools_used']}")