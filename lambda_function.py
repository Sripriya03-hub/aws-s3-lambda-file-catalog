import urllib.parse

import boto3

dynamodb = boto3.resource("dynamodb")
table = dynamodb.Table("FileCatalog")


def lambda_handler(event, context):
    for record in event["Records"]:
        key = urllib.parse.unquote_plus(record["s3"]["object"]["key"])
        size = record["s3"]["object"]["size"]

        table.put_item(
            Item={
                "filename": key,
                "bucket": record["s3"]["bucket"]["name"],
                "sizeBytes": size,
                "uploadedAt": record["eventTime"],
            }
        )

        print(f"Catalogued {key}, {size} bytes")

    return {"status": "ok"}
