import boto3

dynamodb = boto3.client(
    "dynamodb",
    region_name="us-east-1",
    endpoint_url="http://127.0.0.1:8000",
    aws_access_key_id="dummy",
    aws_secret_access_key="dummy",
)

response = dynamodb.list_tables()
print(response)
