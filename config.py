"""
Модуль конфигурации приложения для экспорта пользователей Яндекс 360.
"""

import os
import json
from pathlib import Path
from typing import Optional, Dict, Any
import click
from rich.console import Console
from rich.prompt import Prompt

console = Console()

CONFIG_FILE = Path.home() / '.yandex360_exporter_config.json'


class Config:
    """Класс для управления конфигурацией приложения."""
    
    def __init__(self):
        self.org_id: Optional[str] = None
        self.token: Optional[str] = None
        self.per_page: int = 1000  # Максимальное значение по API
        self.rate_limit: int = 10  # RPS всегда максимум 10 (не настраивается)
        
    def load_config(self) -> bool:
        """Загружает конфигурацию из файла."""
        if CONFIG_FILE.exists():
            try:
                with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.org_id = data.get('org_id')
                    self.token = data.get('token')
                    self.per_page = data.get('per_page', 1000)
                    # rate_limit всегда 10, не загружается из конфигурации
                return True
            except (json.JSONDecodeError, FileNotFoundError):
                return False
        return False
    
    def save_config(self) -> bool:
        """Сохраняет конфигурацию в файл."""
        try:
            data = {
                'org_id': self.org_id,
                'token': self.token,
                'per_page': self.per_page
                # rate_limit не сохраняется, всегда 10
            }
            with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            return True
        except Exception as e:
            console.print(f"[red]Ошибка сохранения конфигурации: {e}[/red]")
            return False
    
    def is_configured(self) -> bool:
        """Проверяет, настроена ли конфигурация."""
        return bool(self.org_id and self.token)
    
    def configure_interactive(self) -> bool:
        """Интерактивная настройка конфигурации."""
        console.print("\n[bold blue]Настройка конфигурации Яндекс 360[/bold blue]")
        console.print("Для работы приложения необходимо указать ID организации и OAuth токен.")
        console.print("Подробнее о получении токена: https://yandex.ru/dev/api360/doc/ru/access")
        console.print(f"[dim]Файл конфигурации: {CONFIG_FILE}[/dim]\n")
        
        # Запрос ID организации
        current_org_id = self.org_id or ""
        org_id = Prompt.ask(
            f"ID организации{f' (текущий: {current_org_id})' if current_org_id else ''}"
        )
        
        # Если пользователь ничего не ввел, используем текущее значение
        if not org_id and current_org_id:
            org_id = current_org_id
        
        if not org_id:
            console.print("[red]ID организации обязателен для настройки![/red]")
            return False
        
        # Запрос токена
        current_token = self.token or ""
        token_display = f"{current_token[:10]}..." if len(current_token) > 10 else current_token
        token = Prompt.ask(
            f"OAuth токен{f' (текущий: {token_display})' if current_token else ''}",
            password=True
        )
        
        # Если пользователь ничего не ввел, используем текущее значение
        if not token and current_token:
            token = current_token
        
        if not token:
            console.print("[red]OAuth токен обязателен для настройки![/red]")
            return False
        
        # Дополнительные настройки
        console.print("\n[bold]Дополнительные настройки:[/bold]")
        
        per_page = Prompt.ask(
            f"Количество пользователей на страницу (1-1000) (текущее: {self.per_page})",
            default="1000"
        )
        
        try:
            per_page = int(per_page)
            if per_page < 1 or per_page > 1000:
                console.print("[yellow]Значение должно быть от 1 до 1000. Используется значение по умолчанию: 1000[/yellow]")
                per_page = 1000
        except ValueError:
            console.print("[yellow]Некорректное значение. Используется значение по умолчанию: 1000[/yellow]")
            per_page = 1000
        
        # RPS всегда 10, не настраивается
        console.print(f"[cyan]Ограничение RPS: {self.rate_limit} (фиксированное значение)[/cyan]")
        
        # Сохранение конфигурации
        self.org_id = org_id
        self.token = token
        self.per_page = per_page
        # rate_limit остается 10, не изменяется
        
        if self.save_config():
            console.print("\n[green]✓ Конфигурация успешно сохранена![/green]")
            return True
        else:
            console.print("\n[red]✗ Ошибка сохранения конфигурации![/red]")
            return False


@click.command()
@click.option('--org-id', help='ID организации Яндекс 360')
@click.option('--token', help='OAuth токен для доступа к API')
@click.option('--per-page', type=int, help='Количество пользователей на страницу (1-1000)', default=1000)
def configure_cli(org_id: Optional[str], token: Optional[str], per_page: int):
    """Настройка конфигурации через командную строку."""
    config = Config()
    config.load_config()
    
    updated = False
    
    if org_id:
        config.org_id = org_id
        updated = True
    
    if token:
        config.token = token
        updated = True
    
    if per_page != 1000:
        if 1 <= per_page <= 1000:
            config.per_page = per_page
            updated = True
        else:
            console.print("[red]Значение per-page должно быть от 1 до 1000[/red]")
            return
    
    # rate_limit всегда 10, не настраивается через CLI
    
    if updated:
        if config.save_config():
            console.print("[green]✓ Конфигурация успешно обновлена![/green]")
        else:
            console.print("[red]✗ Ошибка сохранения конфигурации![/red]")
    else:
        console.print("[yellow]Параметры конфигурации не изменились[/yellow]")


if __name__ == '__main__':
    configure_cli()
