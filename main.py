"""
Главное приложение для экспорта пользователей Яндекс 360.
"""

import asyncio
import sys
from typing import List, Optional

import click
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt, Confirm
from rich.table import Table
from rich.text import Text
from rich import box

from config import Config
from api_client import YandexAPIClient, User, YandexAPIError
from exporters import ExportManager
from logger import get_app_logger, initialize_logging, setup_third_party_logging, get_log_file_path

console = Console()
logger = get_app_logger()


class YandexExporterApp:
    """Основное приложение для экспорта пользователей."""
    
    def __init__(self):
        self.config = Config()
        self.export_manager = ExportManager()
        self.users_cache: List[User] = []
        
    def show_welcome(self):
        """Показывает приветственное сообщение."""
        welcome_text = Text()
        welcome_text.append("Экспорт пользователей ", style="bold blue")
        welcome_text.append("Яндекс 360", style="bold yellow")
        
        panel = Panel(
            welcome_text,
            subtitle="Версия 2.0",
            box=box.DOUBLE,
            padding=(1, 2)
        )
        console.print(panel)
        console.print()
    
    def show_config_status(self):
        """Показывает статус конфигурации."""
        if self.config.is_configured():
            org_id = self.config.org_id
            token_preview = f"{self.config.token[:8]}..." if len(self.config.token) > 8 else "***"
            
            table = Table(title="Текущая конфигурация", box=box.SIMPLE)
            table.add_column("Параметр", style="cyan")
            table.add_column("Значение", style="green")
            
            table.add_row("ID организации", org_id)
            table.add_row("OAuth токен", token_preview)
            table.add_row("Записей на страницу", str(self.config.per_page))
            
            console.print(table)
            
            # Показываем путь к файлу конфигурации
            from config import CONFIG_FILE
            console.print(f"[dim]Файл конфигурации: {CONFIG_FILE}[/dim]")
        else:
            console.print("[red]⚠ Конфигурация не настроена![/red]")
            from config import CONFIG_FILE
            console.print(f"[dim]Файл конфигурации: {CONFIG_FILE}[/dim]")
        
        # Показываем путь к лог-файлу
        log_file_path = get_log_file_path()
        if log_file_path:
            console.print(f"[dim]Лог-файл: {log_file_path}[/dim]")
        
        console.print()
    
    def show_menu(self) -> str:
        """Показывает главное меню и возвращает выбор пользователя."""
        menu_options = [
            "1. Экспорт пользователей в CSV",
            "2. Экспорт пользователей в XLSX", 
            "3. Тест подключения к API",
            "4. Настройка конфигурации",
            "5. Показать информацию о конфигурации",
            "0. Выход"
        ]
        
        console.print("[bold]Главное меню:[/bold]")
        for option in menu_options:
            console.print(f"  {option}")
        console.print()
        
        choice = Prompt.ask(
            "Выберите действие",
            choices=["0", "1", "2", "3", "4", "5"],
            default="0"
        )
        return choice
    
    async def test_api_connection(self) -> bool:
        """Тестирует подключение к API."""
        if not self.config.is_configured():
            console.print("[red]Сначала необходимо настроить конфигурацию![/red]")
            return False
        
        console.print("[yellow]Тестирование подключения к API...[/yellow]")
        
        try:
            async with YandexAPIClient(self.config) as client:
                success = await client.test_connection()
                
                if success:
                    console.print("[green]✓ Подключение к API успешно![/green]")
                    return True
                else:
                    console.print("[red]✗ Ошибка подключения к API[/red]")
                    return False
                    
        except Exception as e:
            logger.error(f"Ошибка тестирования API: {str(e)}", exc_info=True)
            console.print(f"[red]✗ Ошибка тестирования API: {str(e)}[/red]")
            return False
    
    async def load_users(self, force_reload: bool = False) -> List[User]:
        """
        Загружает пользователей из API.
        
        Args:
            force_reload: Принудительная перезагрузка даже если есть кеш
        
        Returns:
            Список пользователей
        """
        if self.users_cache and not force_reload:
            console.print(f"[yellow]Используются кешированные данные ({len(self.users_cache)} пользователей)[/yellow]")
            return self.users_cache
        
        if not self.config.is_configured():
            console.print("[red]Сначала необходимо настроить конфигурацию![/red]")
            return []
        
        try:
            users = []
            async with YandexAPIClient(self.config) as client:
                async for user in client.get_all_users(exclude_robots=True):
                    users.append(user)
            
            self.users_cache = users
            logger.info(f"Загружено пользователей: {len(users)}")
            return users
            
        except YandexAPIError as e:
            logger.error(f"Ошибка API при загрузке пользователей: {e.message}")
            console.print(f"[red]Ошибка API: {e.message}[/red]")
            return []
        except Exception as e:
            logger.error(f"Неожиданная ошибка при загрузке пользователей: {str(e)}", exc_info=True)
            console.print(f"[red]Неожиданная ошибка: {str(e)}[/red]")
            return []
    
    async def export_users(self, format_type: str):
        """
        Экспортирует пользователей в указанном формате.
        
        Args:
            format_type: Формат экспорта ('csv' или 'xlsx')
        """
        console.print(f"[bold]Экспорт пользователей в формат {format_type.upper()}[/bold]")
        
        # Проверяем конфигурацию
        if not self.config.is_configured():
            console.print("[red]Сначала необходимо настроить конфигурацию![/red]")
            return
        
        # Предлагаем перезагрузить данные если есть кеш
        reload_data = False
        if self.users_cache:
            reload_data = Confirm.ask(
                f"Использовать кешированные данные ({len(self.users_cache)} пользователей) или загрузить заново?",
                default=False
            )
        else:
            reload_data = True
        
        # Загружаем пользователей
        users = await self.load_users(force_reload=reload_data)
        
        if not users:
            console.print("[yellow]Нет пользователей для экспорта[/yellow]")
            return
        
        # Показываем статистику
        console.print(f"[cyan]Найдено пользователей для экспорта: {len(users)}[/cyan]")
        
        # Предлагаем указать имя файла
        custom_filename = Prompt.ask(
            f"Укажите имя файла (без расширения) или нажмите Enter для автоматического имени",
            default=""
        )
        
        filename = None
        if custom_filename:
            filename = f"{custom_filename}.{format_type}"
        
        # Выполняем экспорт
        success = await self.export_manager.export(users, format_type, filename)
        
        if success:
            console.print(f"[green]✓ Экспорт в формат {format_type.upper()} завершен успешно![/green]")
        else:
            console.print(f"[red]✗ Ошибка экспорта в формат {format_type.upper()}[/red]")
    
    def configure_app(self):
        """Настраивает конфигурацию приложения."""
        console.print("[bold]Настройка конфигурации[/bold]")
        success = self.config.configure_interactive()
        
        if success:
            # Очищаем кеш пользователей при изменении конфигурации
            self.users_cache = []
            console.print("[green]Конфигурация обновлена. Кеш пользователей очищен.[/green]")
        else:
            console.print("[red]Ошибка настройки конфигурации[/red]")
    
    async def run_interactive(self):
        """Запускает интерактивный режим приложения."""
        self.show_welcome()
        
        # Загружаем существующую конфигурацию
        self.config.load_config()
        
        while True:
            self.show_config_status()
            choice = self.show_menu()
            
            try:
                if choice == "0":
                    console.print("[yellow]До свидания![/yellow]")
                    break
                    
                elif choice == "1":
                    await self.export_users("csv")
                    
                elif choice == "2":
                    await self.export_users("xlsx")
                    
                elif choice == "3":
                    await self.test_api_connection()
                    
                elif choice == "4":
                    self.configure_app()
                    
                elif choice == "5":
                    self.show_config_status()
                    
                else:
                    console.print("[red]Неверный выбор[/red]")
                
                # Пауза перед следующей итерацией
                if choice != "0":
                    console.print()
                    Prompt.ask("Нажмите Enter для продолжения", default="")
                    console.clear()
                    self.show_welcome()
                    
            except KeyboardInterrupt:
                console.print("\n[yellow]Операция прервана пользователем[/yellow]")
                break
            except Exception as e:
                logger.error(f"Неожиданная ошибка в главном меню: {str(e)}", exc_info=True)
                console.print(f"[red]Неожиданная ошибка: {str(e)}[/red]")


@click.command()
@click.option('--configure', is_flag=True, help='Настройка конфигурации')
@click.option('--test', is_flag=True, help='Тест подключения к API')
@click.option('--export', type=click.Choice(['csv', 'xlsx']), help='Экспорт в указанном формате')
@click.option('--filename', help='Имя файла для экспорта')
def main(configure: bool, test: bool, export: Optional[str], filename: Optional[str]):
    """
    Экспорт пользователей Яндекс 360.
    
    Приложение позволяет экспортировать список пользователей организации 
    Яндекс 360 в форматы CSV и XLSX с использованием современного API.
    """
    # Инициализируем систему логирования при старте приложения
    log_file = initialize_logging()
    setup_third_party_logging()
    
    logger = get_app_logger()
    logger.info("Запуск приложения Yandex 360 Exporter")
    logger.info(f"Лог-файл: {log_file}")
    
    app = YandexExporterApp()
    
    # Загружаем конфигурацию
    app.config.load_config()
    
    try:
        if configure:
            # Режим настройки конфигурации
            app.configure_app()
            
        elif test:
            # Режим тестирования подключения
            async def test_connection():
                await app.test_api_connection()
            asyncio.run(test_connection())
            
        elif export:
            # Режим экспорта
            async def export_data():
                # Устанавливаем имя файла если указано
                if filename:
                    export_filename = f"{filename}.{export}"
                else:
                    export_filename = None
                
                users = await app.load_users()
                if users:
                    await app.export_manager.export(users, export, export_filename)
                else:
                    console.print("[red]Не удалось загрузить пользователей[/red]")
            
            asyncio.run(export_data())
            
        else:
            # Интерактивный режим
            asyncio.run(app.run_interactive())
            
    except KeyboardInterrupt:
        console.print("\n[yellow]Программа прервана пользователем[/yellow]")
        sys.exit(0)
    except Exception as e:
        logger.error(f"Критическая ошибка приложения: {str(e)}", exc_info=True)
        console.print(f"[red]Критическая ошибка: {str(e)}[/red]")
        sys.exit(1)


if __name__ == '__main__':
    main()
