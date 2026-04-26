-- Выполняется один раз при первой инициализации контейнера postgres.
-- Создаёт отдельную БД для бота, чтобы не смешивать с данными Marzban.
CREATE DATABASE vpnbot;
GRANT ALL PRIVILEGES ON DATABASE vpnbot TO marzban;
