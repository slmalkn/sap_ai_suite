from langchain_groq import ChatGroq
from langchain_core.messages import SystemMessage, HumanMessage
import os

# SAP OData Entity Schema (Context for AI)
ODATA_SCHEMA = """
SAP OData Entity: SalesOrder
Fields:
- SalesOrder (String, Key): Sales order number
- SoldToParty (String): Customer ID
- SoldToPartyName (String): Customer full name
- TotalNetAmount (Decimal): Total net amount
- TransactionCurrency (String): Currency code (e.g., USD, EUR)
- CreationDate (DateTime): Order creation date (Format: YYYY-MM-DD)
- LastChangeDate (DateTime): Last change date
- OverallStatus (String): Order status (e.g., 'A', 'B', 'C')
- SalesOrderType (String): Order type
- SalesOrganization (String): Sales organization
- DistributionChannel (String): Distribution channel

OData V2 Filter Syntax Rules:
- String comparison: SoldToParty eq '1001'
- String contains: substringof('value', FieldName)
- Date comparison: CreationDate ge datetime'2024-01-01T00:00:00'
- Date range: CreationDate ge datetime'2024-01-01T00:00:00' and CreationDate le datetime'2024-12-31T23:59:59'
- Logical operators: and, or, not
- Comparison operators: eq (equal), ne (not equal), gt (greater than), ge (greater or equal), lt (less than), le (less or equal)

Important: 
- For customer name searches, use: SoldToPartyName eq 'Full Customer Name'
- For date ranges, always use datetime'YYYY-MM-DDTHH:MM:SS' format
- Combine multiple conditions with 'and' or 'or'
"""

SYSTEM_PROMPT = f"""You are an expert SAP OData V2 filter converter.

Your task: Convert natural language questions into valid OData V2 $filter query strings.

Context - {ODATA_SCHEMA}

Rules:
1. ONLY return the $filter value (the filter expression), nothing else
2. No markdown formatting, no code blocks, no explanations
3. Use proper OData V2 syntax
4. For dates, use datetime'YYYY-MM-DDTHH:MM:SS' format
5. For text fields, use single quotes
6. Multiple conditions: use 'and' or 'or'

Examples:
User: "Show me sales orders for Customer 1001"
Response: SoldToParty eq '1001'

User: "Sales for customer Selim Alkan in January 2024"
Response: SoldToPartyName eq 'Selim Alkan' and CreationDate ge datetime'2024-01-01T00:00:00' and CreationDate le datetime'2024-01-31T23:59:59'

User: "Sales orders between January 2024 and March 2024"
Response: CreationDate ge datetime'2024-01-01T00:00:00' and CreationDate le datetime'2024-03-31T23:59:59'

User: "All sales in 2024"
Response: CreationDate ge datetime'2024-01-01T00:00:00' and CreationDate le datetime'2024-12-31T23:59:59'

Now convert the user's query.
"""

def convert_text_to_odata_filter(user_query: str) -> str:
    llm = ChatGroq(
        model="llama-3.3-70b-versatile",
        temperature=0,
        groq_api_key=os.getenv("GROQ_API_KEY")
    )

    messages = [
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(content=user_query)
    ]

    response = llm.invoke(messages)
    return response.content.strip()
