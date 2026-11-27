output "instance_id" {
  description = "ID da instância para diagnóstico no console EC2."
  value       = aws_instance.app.id
}

output "public_ip" {
  description = "IPv4 público atual da instância."
  value       = aws_instance.app.public_ip
}

output "app_url" {
  description = "Endereço da aplicação quando a inicialização estiver concluída."
  value       = "http://${aws_instance.app.public_ip}"
}
