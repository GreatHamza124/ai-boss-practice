import httpx
import os
from dotenv import load_dotenv
import base64
import json

load_dotenv()

CLIENT_ID = os.getenv("XERO_CLIENT_ID")
CLIENT_SECRET = os.getenv("XERO_CLIENT_SECRET")
REDIRECT_URI = os.getenv("XERO_REDIRECT_URI")

XERO_AUTH_URL = "https://login.xero.com/identity/connect/authorize"
XERO_TOKEN_URL = "https://identity.xero.com/connect/token"
XERO_API_URL = "https://api.xero.com/api.xro/2.0"

SCOPES = "openid profile email accounting.transactions.read accounting.reports.read offline_access"

def get_auth_url():
    params = {
        "response_type": "code",
        "client_id": CLIENT_ID,
        "redirect_uri": REDIRECT_URI,
        "scope": SCOPES,
        "state": "aiboss"
    }
    query = "&".join([f"{k}={v}" for k, v in params.items()])
    return f"{XERO_AUTH_URL}?{query}"

async def exchange_code_for_token(code: str):
    credentials = base64.b64encode(
        f"{CLIENT_ID}:{CLIENT_SECRET}".encode()
    ).decode()
    
    async with httpx.AsyncClient() as client:
        response = await client.post(
            XERO_TOKEN_URL,
            headers={
                "Authorization": f"Basic {credentials}",
                "Content-Type": "application/x-www-form-urlencoded"
            },
            data={
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": REDIRECT_URI
            }
        )
    return response.json()

async def get_bank_summary(access_token: str, tenant_id: str):
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{XERO_API_URL}/Accounts",
            headers={
                "Authorization": f"Bearer {access_token}",
                "Xero-tenant-id": tenant_id,
                "Accept": "application/json"
            }
        )
    
    accounts = response.json().get("Accounts", [])
    
    # Extract key financial figures
    bank_balance = sum(
        a.get("Balance", 0) 
        for a in accounts 
        if a.get("Type") == "BANK"
    )
    
    accounts_receivable = sum(
        a.get("Balance", 0)
        for a in accounts
        if a.get("Type") == "DEBTOR"
    )
    
    accounts_payable = sum(
        a.get("Balance", 0)
        for a in accounts
        if a.get("Type") == "CREDITOR"
    )
    
    return {
        "bank_balance": bank_balance,
        "accounts_receivable": accounts_receivable,
        "accounts_payable": accounts_payable
    }