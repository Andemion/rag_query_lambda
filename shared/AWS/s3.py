import logging
import os
import io
import uuid

from boto3 import Session
from botocore.exceptions import ClientError
from boto3.s3.transfer import S3Transfer

s3_region_name = os.getenv('AMAZON_REGION')


class S3Client:
    def __init__(self, aws_session: Session, logger: logging.Logger):
        self.client = aws_session.client('s3', region_name=s3_region_name)
        self.logger = logger


    def get_file_metadata(self, bucket_name: str, file_key: str) -> dict:
        """
        Gets file metadata from S3 bucket and returns them in a dictionary

        :param bucket_name: S3 bucket name to query
        :param file_key: S3 file key whose metadata is to be retrieved
        """
        metadata = self.client.head_object(Bucket=bucket_name, Key=file_key)
        return metadata

    def download_file_fs(self, bucket_name: str, file_key: str, local_dir: str) -> str:
        """
        Downloads file from given bucket_name and file_key to local_dir

        :param bucket_name: S3 bucket name to download from
        :param file_key: S3 file key to download
        :param local_dir: destination directory (WARNING : no directory existence check)
        """
        local_path = os.path.join(local_dir, file_key)
        self.logger.info(f"Downloading from s3 : bucket_name={bucket_name}, key={file_key}")
        self.client.download_file(bucket_name, file_key, local_path)
        return local_path

    def download_file_byte_buffer(self, bucket_name: str, file_key: str) -> io.BytesIO:
        """
        Downloads file from given bucket_name and file_key to bytes stream in memory

        :param bucket_name: S3 bucket name to download from
        :param file_key: S3 file key to download
        :return: bytes stream containing file contents
        """
        # Télécharge un fichier depuis S3 et le garde en mémoire sous forme de BytesIO
        file_buffer = io.BytesIO()
        self.logger.info(f"Downloading from s3 : bucket_name={bucket_name}, key={file_key}")
        self.client.download_fileobj(bucket_name, file_key, file_buffer)

        # Remettre le curseur du buffer au début pour la lecture côté appelant
        file_buffer.seek(0)

        return file_buffer

    def upload_image_to_s3(self, image_bytes, bucket_name, file_key, image_ext="JPG", metadata=None, prefix=""):

        s3_image_output_filename = ""
        if len(prefix) > 0:
            s3_image_output_filename = f"{prefix}/"
        s3_image_output_filename = f"{s3_image_output_filename}{file_key}.{image_ext}"

        self.logger.info(f"Uploading on s3 : bucket_name={bucket_name}, key={s3_image_output_filename}")
        self.client.put_object(
            Bucket=bucket_name,
            Key=s3_image_output_filename,
            Body=image_bytes,
            ContentType=f'image/{image_ext}',
            Metadata=metadata or {}  # Ajouter des métadonnées si présentes
        )

    def create_presigned_url(self, bucket_name, file_key, expiration=3600):

        try:
            response = self.client.generate_presigned_url('get_object',
                                                        Params={'Bucket': bucket_name,
                                                                'Key': file_key},
                                                        ExpiresIn=expiration)
            self.logger.info("create_presigned_url : %s", file_key)
        except ClientError as e:
            logging.error(f"Error = {e}")
            return None

        return response

    def upload_byte_pdf_to_s3(self, byte_pdf, bucket_name, s3_id=None):
        if s3_id is None:
            s3_id = str(uuid.uuid1())

        filepath = "/tmp/new_file.pdf"

        with open(filepath, 'wb') as f:
            f.write(byte_pdf.read())
            f.close()

        try:
            transfer = S3Transfer(self.client)
            transfer.upload_file(filepath, bucket_name, key=s3_id)
        except Exception as error:
            print(str(error))
        finally:
            os.remove(filepath)

        return s3_id