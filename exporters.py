"""
Модули экспорта данных пользователей в различные форматы.
"""

import csv
from pathlib import Path
from typing import List, Dict, Any
from datetime import datetime
from abc import ABC, abstractmethod

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
from rich.console import Console

from api_client import User
from logger import LoggerMixin

console = Console()


class BaseExporter(ABC, LoggerMixin):
    """Базовый класс для экспортеров."""
    
    def __init__(self):
        super().__init__()
        self.exported_count = 0
    
    @abstractmethod
    async def export(self, users: List[User], filename: str) -> bool:
        """Экспортирует пользователей в файл."""
        pass
    
    def _get_export_filename(self, base_name: str, extension: str) -> str:
        """Генерирует имя файла для экспорта с временной меткой."""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        return f"{base_name}_{timestamp}.{extension}"
    
    def _prepare_export_data(self, users: List[User]) -> List[Dict[str, Any]]:
        """Подготавливает данные для экспорта."""
        export_data = []
        for user in users:
            export_data.append(user.to_dict())
        return export_data


class CSVExporter(BaseExporter):
    """Экспортер в формат CSV."""
    
    async def export(self, users: List[User], filename: str = None) -> bool:
        """
        Экспортирует пользователей в CSV файл.
        
        Args:
            users: Список пользователей для экспорта
            filename: Имя файла (если не указано, генерируется автоматически)
        
        Returns:
            True если экспорт успешен, False иначе
        """
        if not users:
            console.print("[yellow]Нет данных для экспорта[/yellow]")
            return False
        
        if filename is None:
            filename = self._get_export_filename('users', 'csv')
        
        try:
            self.log_info(f"Начало экспорта {len(users)} пользователей в CSV: {filename}")
            
            # Подготавливаем данные
            export_data = self._prepare_export_data(users)
            
            # Получаем заголовки из первой записи
            headers = list(export_data[0].keys()) if export_data else []
            
            # Записываем в CSV файл
            with open(filename, 'w', newline='', encoding='utf-8-sig') as csvfile:
                writer = csv.DictWriter(csvfile, fieldnames=headers)
                
                # Записываем заголовки
                writer.writeheader()
                
                # Записываем данные
                for row in export_data:
                    writer.writerow(row)
                    self.exported_count += 1
            
            self.log_info(f"Успешно экспортировано {self.exported_count} пользователей в {filename}")
            console.print(f"[green]✓ Успешно экспортировано {self.exported_count} пользователей в {filename}[/green]")
            return True
            
        except Exception as e:
            error_msg = f"Ошибка экспорта в CSV: {str(e)}"
            self.log_error(error_msg, exc_info=True)
            console.print(f"[red]✗ {error_msg}[/red]")
            return False


class XLSXExporter(BaseExporter):
    """Экспортер в формат XLSX."""
    
    async def export(self, users: List[User], filename: str = None) -> bool:
        """
        Экспортирует пользователей в XLSX файл.
        
        Args:
            users: Список пользователей для экспорта
            filename: Имя файла (если не указано, генерируется автоматически)
        
        Returns:
            True если экспорт успешен, False иначе
        """
        if not users:
            console.print("[yellow]Нет данных для экспорта[/yellow]")
            return False
        
        if filename is None:
            filename = self._get_export_filename('users', 'xlsx')
        
        try:
            self.log_info(f"Начало экспорта {len(users)} пользователей в XLSX: {filename}")
            
            # Создаем новую рабочую книгу
            wb = Workbook()
            ws = wb.active
            ws.title = "Пользователи"
            
            # Подготавливаем данные
            export_data = self._prepare_export_data(users)
            
            if not export_data:
                console.print("[yellow]Нет данных для экспорта[/yellow]")
                return False
            
            headers = list(export_data[0].keys())
            
            # Настраиваем стили
            header_font = Font(bold=True, color="FFFFFF")
            header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
            header_alignment = Alignment(horizontal="center", vertical="center")
            
            # Записываем заголовки
            for col_num, header in enumerate(headers, 1):
                cell = ws.cell(row=1, column=col_num)
                cell.value = header
                cell.font = header_font
                cell.fill = header_fill
                cell.alignment = header_alignment
            
            # Записываем данные
            for row_num, row_data in enumerate(export_data, 2):
                for col_num, header in enumerate(headers, 1):
                    cell = ws.cell(row=row_num, column=col_num)
                    value = row_data.get(header, '')
                    cell.value = value
                self.exported_count += 1
            
            # Автоматически подгоняем ширину колонок
            for column in ws.columns:
                max_length = 0
                column_letter = get_column_letter(column[0].column)
                
                for cell in column:
                    try:
                        if len(str(cell.value)) > max_length:
                            max_length = len(str(cell.value))
                    except:
                        pass
                
                # Устанавливаем ширину с небольшим запасом
                adjusted_width = min(max_length + 2, 50)  # Максимум 50 символов
                ws.column_dimensions[column_letter].width = adjusted_width
            
            # Замораживаем первую строку (заголовки)
            ws.freeze_panes = 'A2'
            
            # Добавляем автофильтр к первой строке
            if export_data:
                # Определяем диапазон данных для автофильтра
                last_column = get_column_letter(len(headers))
                last_row = len(export_data) + 1  # +1 для заголовка
                filter_range = f'A1:{last_column}{last_row}'
                ws.auto_filter.ref = filter_range
            
            # Сохраняем файл
            wb.save(filename)
            
            self.log_info(f"Успешно экспортировано {self.exported_count} пользователей в {filename}")
            console.print(f"[green]✓ Успешно экспортировано {self.exported_count} пользователей в {filename}[/green]")
            return True
            
        except Exception as e:
            error_msg = f"Ошибка экспорта в XLSX: {str(e)}"
            self.log_error(error_msg, exc_info=True)
            console.print(f"[red]✗ {error_msg}[/red]")
            return False


class ExportManager(LoggerMixin):
    """Менеджер экспорта, управляющий различными форматами."""
    
    def __init__(self):
        super().__init__()
        self.exporters = {
            'csv': CSVExporter(),
            'xlsx': XLSXExporter()
        }
    
    async def export(self, users: List[User], format_type: str, filename: str = None) -> bool:
        """
        Экспортирует пользователей в указанном формате.
        
        Args:
            users: Список пользователей для экспорта
            format_type: Тип формата ('csv' или 'xlsx')
            filename: Имя файла (опционально)
        
        Returns:
            True если экспорт успешен, False иначе
        """
        if format_type not in self.exporters:
            error_msg = f"Неподдерживаемый формат экспорта: {format_type}"
            self.log_error(error_msg)
            console.print(f"[red]✗ {error_msg}[/red]")
            return False
        
        if not users:
            console.print("[yellow]Нет пользователей для экспорта[/yellow]")
            return False
        
        # Фильтруем роботов (дополнительная проверка)
        filtered_users = [user for user in users if not user.is_robot]
        
        if len(filtered_users) != len(users):
            excluded_count = len(users) - len(filtered_users)
            self.log_info(f"Исключено роботов: {excluded_count}")
            console.print(f"[yellow]Исключено роботов из экспорта: {excluded_count}[/yellow]")
        
        self.log_info(f"Экспорт {len(filtered_users)} пользователей в формат {format_type.upper()}")
        
        exporter = self.exporters[format_type]
        return await exporter.export(filtered_users, filename)
    
    def get_supported_formats(self) -> List[str]:
        """Возвращает список поддерживаемых форматов экспорта."""
        return list(self.exporters.keys())
