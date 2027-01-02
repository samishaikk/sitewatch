resource "aws_cloudwatch_log_group" "lambda" {
  name              = "/aws/lambda/sitewatch"
  retention_in_days = 14
}