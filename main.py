from fastapi import FastAPI # Import the core framework to create the web server
from fastapi.middleware.cors import CORSMiddleware # Import security settings to allow our frontend to talk to this backend
from pydantic import BaseModel # Import a tool to define what 'shape' our incoming data should have
from agents import agent_executor # Import the compiled LangGraph machine we built on Day 4
from xero_auth import get_auth_url, exchange_code_for_token, get_bank_summary
from fastapi.responses import RedirectResponse
from pdf_export import generate_decision_memo
from fastapi.responses import Response

app = FastAPI() # Create an instance of the API; this is like initializing your app

# CORS (Cross-Origin Resource Sharing) configuration
# This is a security feature. By default, browsers block websites from talking to APIs on different 'origins'
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"], # Specifically allow your Next.js frontend (usually port 3000)
    allow_methods=["*"], # Allow all HTTP methods (GET, POST, etc.)
    allow_headers=["*"] # Allow all headers (you can restrict this in production for better security)
)

# Define the data structure for a Chat request; this tells FastAPI what fields to expect when the frontend sends a request to the /api/chat endpoint
class ChatRequest(BaseModel):
    question: str # The user's question as a string
    financial_data: dict # A dictionary to hold any financial data the user wants to include (like cash, burn rate, etc.)

# This class defines the "Schema" - exactly what fields the frontend must send us
class RunwayRequest(BaseModel):
    cash: float # Expect a decimal number for current cash
    accounts_receivable: float # Expect a decimal for money owed to the business
    accounts_payable: float # Expect a decimal for money the business owes others
    burn_rate: float # Expect a decimal for how much money is spent each month

@app.get("/") # Define a 'GET' route for the home URL (e.g., http://localhost:8000/)
def root(): # The function that runs when someone visits the home URL
    return {"message": "AI-BOSS API running"} # Return a simple JSON response to show it works

@app.post("/api/chat") # The main 'Brain' endpoint for the AI agents; this is where the frontend will send the user's question and financial data
async def chat(request: ChatRequest): # The function that runs when a POST request is made to /api/chat; it takes a 'ChatRequest' object which FastAPI will automatically fill with the incoming data
    result = agent_executor.invoke({ # Call the compiled agent workflow with an initial state that includes the user's question and financial data; this will run through all the agents we defined and return a final answer along with any intermediate results
        "question": request.question,
        "financial_data": request.financial_data,
        "runway_result": {},
        "simulation_result": {},
        "policy_result": {},
        "final_answer": "",
        "tools_used": []
    })
    
    # Return a clean JSON package back to the frontend
    return {
        "answer": result["final_answer"],
        "tools_used": result["tools_used"],
        "runway": result["runway_result"],
        "policy": result["policy_result"]
    }

# Define a 'POST' route; used when sending data to the server
@app.post("/api/runway")
def calculate_runway(data: RunwayRequest): # The function that runs, using 'RunwayRequest' to validate data
    # Calculate total liquid cash: (Current Cash + Money Coming In) - Money Going Out
    available = data.cash + data.accounts_receivable - data.accounts_payable
    
    # Calculate months left: Total Cash divided by Monthly Spending
    months = available / data.burn_rate
    
    risk = "safe" # Set a default status of 'safe'
    if months < 3: risk = "danger"
    elif months < 6: risk = "warning"
    
    return {
        "runway_months": round(months, 1), # Round to one decimal place (e.g., 4.5)
        "available_cash": available, # The total cash figure we calculated
        "risk_level": risk, # The risk level based on the runway
        # A string showing the actual math so the user knows how we got the answer
        "calculation": f"({data.cash} + {data.accounts_receivable} - {data.accounts_payable}) / {data.burn_rate} = {round(months, 1)} months"
    }

# In-memory token storage (use database in production)
xero_tokens = {}

@app.get("/api/xero/connect")
def xero_connect():
    return RedirectResponse(get_auth_url())

@app.get("/api/xero/callback")
async def xero_callback(code: str, state: str):
    tokens = await exchange_code_for_token(code)
    xero_tokens["latest"] = tokens
    return {"message": "Xero connected!", "token_type": tokens.get("token_type")}

@app.get("/api/xero/data")
async def xero_data():
    if "latest" not in xero_tokens:
        return {"error": "Not connected to Xero"}
    
    token = xero_tokens["latest"]["access_token"]
    # In real app, get tenant_id from token
    return {"message": "Connected", "token_preview": token[:20] + "..."}

class ExportRequest(BaseModel):
    question: str
    runway_result: dict
    simulation_result: dict
    policy_result: dict
    final_answer: str

@app.post("/api/export/pdf")
async def export_pdf(request: ExportRequest):
    pdf_bytes = generate_decision_memo(
        request.question,
        request.runway_result,
        request.simulation_result,
        request.policy_result,
        request.final_answer
    )
    
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": "attachment; filename=ai-boss-decision-memo.pdf"}
    )