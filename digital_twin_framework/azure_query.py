import os
from azure.identity import DefaultAzureCredential
from azure.digitaltwins.core import DigitalTwinsClient

# ADT endpoint URL from environment
ADT_URL = os.environ.get("ADT_ENDPOINT_URL", "REPLACE_WITH_YOUR_ADT_ENDPOINT")

def main():
    if ADT_URL == "REPLACE_WITH_YOUR_ADT_ENDPOINT":
        print("Error: ADT endpoint URL not set.")
        return

    # handles auth via Azure CLI, env vars, or managed identity
    try:
        credential = DefaultAzureCredential()
        client = DigitalTwinsClient(ADT_URL, credential)
    except Exception as auth_error:
        print(f"Failed to authenticate: {auth_error}")
        return

    query_expression = "SELECT * FROM digitaltwins"

    print(f"Querying ADT: {ADT_URL}")

    try:
        query_result = client.query_twins(query_expression)

        count = 0
        for twin in query_result:
            print(twin)
            count += 1

        print(f"Retrieved {count} twin(s).")

    except Exception as query_error:
        print(f"Query error: {query_error}")

if __name__ == "__main__":
    main()