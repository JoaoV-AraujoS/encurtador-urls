locals {
  source_path = "${path.module}/.."
  application_files = setunion(
    toset(["compose.yaml", "Dockerfile", "requirements.txt", "alembic.ini", ".dockerignore"]),
    fileset(local.source_path, "app/**/*.py"),
    fileset(local.source_path, "app/static/**/*.{html,css,js}"),
    fileset(local.source_path, "migrations/**/*.{py,mako}"),
  )
}

data "archive_file" "app" {
  type        = "zip"
  output_path = "${path.module}/.terraform/encurtador.zip"

  dynamic "source" {
    for_each = local.application_files
    content {
      filename = source.value
      content  = replace(file("${local.source_path}/${source.value}"), "\r\n", "\n")
    }
  }
}

resource "aws_s3_bucket" "artifact" {
  bucket_prefix = "encurtador-academy-"
}

resource "aws_s3_bucket_public_access_block" "artifact" {
  bucket = aws_s3_bucket.artifact.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_object" "app" {
  bucket                 = aws_s3_bucket.artifact.id
  key                    = "encurtador.zip"
  source                 = data.archive_file.app.output_path
  source_hash            = data.archive_file.app.output_sha256
  server_side_encryption = "AES256"

  depends_on = [aws_s3_bucket_public_access_block.artifact]
}
