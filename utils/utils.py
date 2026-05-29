import os

import boto3

s3_region_name = os.getenv('AMAZON_REGION')

client = boto3.client("s3", region_name=s3_region_name)


class Utils:
    @staticmethod
    def download_pdf_from_s3(file_name, bucket_name, file_path):
        with open(file_path, 'wb') as f:
            client.download_fileobj(bucket_name, file_name, f)
            f.close()
        return file_path
