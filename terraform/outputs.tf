output "production_url" {
  value = "http://${aws_lb.main.dns_name}"
}

output "staging_url" {
  value = "http://${aws_lb.main.dns_name}:8080"
}

output "ecs_cluster_name" {
  value = aws_ecs_cluster.main.name
}