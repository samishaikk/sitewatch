resource "aws_scheduler_schedule" "every_15_minutes" {
  name                = "sitewatch-every-15-minutes"
  schedule_expression = "cron(0/15 * * * ? *)"

  flexible_time_window {
    mode = "OFF"
  }

  target {
    arn      = aws_lambda_function.monitor.arn
    role_arn = aws_iam_role.scheduler.arn
    input    = jsonencode({})
  }
}