data "archive_file" "lambda" {
  type        = "zip"
  output_path = "${path.module}/build/lambda.zip"

  source {
    filename = "monitor/__init__.py"
    content  = file("${path.module}/../monitor/__init__.py")
  }

  source {
    filename = "monitor/checks.py"
    content  = file("${path.module}/../monitor/checks.py")
  }

  source {
    filename = "monitor/store.py"
    content  = file("${path.module}/../monitor/store.py")
  }

  source {
    filename = "monitor/handler.py"
    content  = file("${path.module}/../monitor/handler.py")
  }
}

resource "aws_lambda_function" "monitor" {
  function_name    = "sitewatch"
  role             = aws_iam_role.lambda.arn
  runtime          = "python3.12"
  handler          = "monitor.handler.lambda_handler"
  filename         = data.archive_file.lambda.output_path
  source_code_hash = data.archive_file.lambda.output_base64sha256
  timeout          = 120
  memory_size      = 128

  environment {
    variables = {
      RESULTS_TABLE = aws_dynamodb_table.results.name
      MONITOR_EMAIL = var.monitor_email
    }
  }

  depends_on = [aws_cloudwatch_log_group.lambda]
}