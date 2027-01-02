resource "aws_dynamodb_table" "results" {
  name         = "sitewatch-results"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "check_name"
  range_key    = "checked_at"

  attribute {
    name = "check_name"
    type = "S"
  }

  attribute {
    name = "checked_at"
    type = "S"
  }

  ttl {
    attribute_name = "expires_at"
    enabled        = true
  }
}