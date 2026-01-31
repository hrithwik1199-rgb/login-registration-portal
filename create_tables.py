import boto3

dynamodb = boto3.resource(
    "dynamodb",
    region_name="us-east-1",
    endpoint_url="http://localhost:8000",
    aws_access_key_id="dummy",
    aws_secret_access_key="dummy"
)

table = dynamodb.create_table(
    TableName="users",
    KeySchema=[
        {"AttributeName": "email", "KeyType": "HASH"}
    ],
    AttributeDefinitions=[
        {"AttributeName": "email", "AttributeType": "S"}
    ],
    BillingMode="PAY_PER_REQUEST"  # ignored locally
)

table.wait_until_exists()
print("✅ users table created locally")
