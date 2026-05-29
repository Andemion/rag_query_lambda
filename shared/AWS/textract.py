import os

from boto3 import Session

s3_region_name = os.getenv('AMAZON_REGION')


class TextractClient:
    def __init__(self, aws_session: Session, logger):
        self.client = aws_session.client('textract', region_name=s3_region_name)
        self.logger = logger

    def request_2_textract(self, name, bucket_name):
        self.logger.info(f'Requesting Textract for {name} on bucket {bucket_name}')
        response = self.client.analyze_document(
            Document={
                'S3Object': {
                    'Bucket': bucket_name,
                    'Name': name,
                },
            },
            FeatureTypes=[
                'TABLES',
            ]
        )
        return response
