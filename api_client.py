"""
API клиент для работы с Яндекс 360 Directory API.
"""

import asyncio
import time
from typing import List, Dict, Any, Optional, AsyncGenerator
from dataclasses import dataclass
from datetime import datetime

import httpx
from asyncio_throttle import Throttler
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn

from logger import LoggerMixin
from config import Config

console = Console()


@dataclass
class User:
    """Класс для представления пользователя Яндекс 360."""
    
    id: str
    nickname: str
    email: str
    first_name: str
    last_name: str
    middle_name: str
    display_name: str
    position: str
    department_id: int
    gender: str
    about: str
    birthday: str
    is_admin: bool
    is_robot: bool
    is_dismissed: bool
    is_enabled: bool
    timezone: str
    language: str
    created_at: str
    updated_at: str
    is_enabled_updated_at: Optional[str] = None
    
    @classmethod
    def from_api_response(cls, data: Dict[str, Any]) -> 'User':
        """Создает объект User из ответа API."""
        name = data.get('name', {})
        
        # Формируем отображаемое имя
        display_parts = []
        if name.get('last'):
            display_parts.append(name['last'])
        if name.get('first'):
            display_parts.append(name['first'])
        if name.get('middle'):
            display_parts.append(name['middle'])
        
        display_name = ' '.join(display_parts) if display_parts else data.get('nickname', '')
        
        return cls(
            id=data.get('id', ''),
            nickname=data.get('nickname', ''),
            email=data.get('email', ''),
            first_name=name.get('first', ''),
            last_name=name.get('last', ''),
            middle_name=name.get('middle', ''),
            display_name=display_name,
            position=data.get('position', ''),
            department_id=data.get('departmentId', 0),
            gender=data.get('gender', ''),
            about=data.get('about', ''),
            birthday=data.get('birthday', ''),
            is_admin=data.get('isAdmin', False),
            is_robot=data.get('isRobot', False),
            is_dismissed=data.get('isDismissed', False),
            is_enabled=data.get('isEnabled', False),
            timezone=data.get('timezone', ''),
            language=data.get('language', ''),
            created_at=data.get('createdAt', ''),
            updated_at=data.get('updatedAt', ''),
            is_enabled_updated_at=data.get('isEnabledUpdatedAt')
        )
    
    def to_dict(self) -> Dict[str, Any]:
        """Преобразует объект User в словарь для экспорта."""
        # Форматируем дату изменения статуса
        formatted_date = ''
        if self.is_enabled_updated_at:
            try:
                # Парсим ISO дату и форматируем в читаемый вид
                from datetime import datetime
                dt = datetime.fromisoformat(self.is_enabled_updated_at.replace('Z', '+00:00'))
                formatted_date = dt.strftime('%Y-%m-%d %H:%M:%S')
            except (ValueError, AttributeError):
                # Если не удалось распарсить, оставляем как есть
                formatted_date = self.is_enabled_updated_at
        
        return {
            'ID': self.id,
            'Логин': self.nickname,
            'Email': self.email,
            'Имя': self.first_name,
            'Фамилия': self.last_name,
            'Отчество': self.middle_name,
            'Отображаемое имя': self.display_name,
            'Должность': self.position,
            'Пол': self.gender,
            'Описание': self.about,
            'День рождения': self.birthday,
            'Администратор': 'Да' if self.is_admin else 'Нет',
            'Активен': 'Да' if self.is_enabled else 'Нет',
            'Часовой пояс': self.timezone,
            'Язык': self.language,
            'Дата изменения статуса': formatted_date
        }


class YandexAPIError(Exception):
    """Исключение для ошибок API Яндекс 360."""
    
    def __init__(self, message: str, status_code: Optional[int] = None, response_data: Optional[Dict] = None):
        self.message = message
        self.status_code = status_code
        self.response_data = response_data
        super().__init__(self.message)


class YandexAPIClient(LoggerMixin):
    """Клиент для работы с API Яндекс 360."""
    
    def __init__(self, config: Config):
        super().__init__()
        self.config = config
        self.base_url = "https://api360.yandex.net/directory/v1"
        
        # Создаем ограничитель скорости запросов
        self.throttler = Throttler(rate_limit=config.rate_limit, period=1.0)
        
        # Настраиваем HTTP клиент
        self.client = httpx.AsyncClient(
            timeout=httpx.Timeout(30.0),
            headers={
                'Authorization': f'OAuth {config.token}',
                'Content-Type': 'application/json'
            }
        )
        
        self.log_info(f"Инициализирован API клиент для организации {config.org_id}")
    
    async def __aenter__(self):
        """Асинхронный контекстный менеджер - вход."""
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Асинхронный контекстный менеджер - выход."""
        await self.close()
    
    async def close(self):
        """Закрывает HTTP клиент."""
        await self.client.aclose()
    
    async def _make_request(self, method: str, endpoint: str, **kwargs) -> Dict[str, Any]:
        """
        Выполняет HTTP запрос с ограничением скорости и обработкой ошибок.
        
        Args:
            method: HTTP метод
            endpoint: Конечная точка API
            **kwargs: Дополнительные параметры для запроса
        
        Returns:
            Данные ответа в формате JSON
        
        Raises:
            YandexAPIError: При ошибках API
        """
        url = f"{self.base_url}{endpoint}"
        
        # Применяем ограничение скорости
        async with self.throttler:
            try:
                self.log_debug(f"Выполняется запрос: {method} {url}")
                response = await self.client.request(method, url, **kwargs)
                
                # Проверяем статус ответа
                if response.status_code == 200:
                    data = response.json()
                    self.log_debug(f"Успешный ответ от {url}")
                    return data
                else:
                    # Обрабатываем ошибки
                    error_data = None
                    try:
                        error_data = response.json()
                    except:
                        pass
                    
                    error_msg = f"Ошибка API: {response.status_code}"
                    if error_data and 'message' in error_data:
                        error_msg += f" - {error_data['message']}"
                    
                    self.log_error(f"Ошибка запроса к {url}: {error_msg}")
                    raise YandexAPIError(error_msg, response.status_code, error_data)
                    
            except httpx.RequestError as e:
                error_msg = f"Ошибка сетевого запроса: {str(e)}"
                self.log_error(error_msg, exc_info=True)
                raise YandexAPIError(error_msg)
            except YandexAPIError:
                raise
            except Exception as e:
                error_msg = f"Неожиданная ошибка: {str(e)}"
                self.log_error(error_msg, exc_info=True)
                raise YandexAPIError(error_msg)
    
    async def get_users_page(self, page: int = 1) -> Dict[str, Any]:
        """
        Получает страницу пользователей.
        
        Args:
            page: Номер страницы (начиная с 1)
        
        Returns:
            Ответ API со списком пользователей и метаданными пагинации
        """
        endpoint = f"/org/{self.config.org_id}/users"
        params = {
            'page': page,
            'perPage': self.config.per_page
        }
        
        return await self._make_request('GET', endpoint, params=params)
    
    async def get_all_users(self, exclude_robots: bool = True) -> AsyncGenerator[User, None]:
        """
        Получает всех пользователей организации с пагинацией.
        
        Args:
            exclude_robots: Исключить роботов из результата
        
        Yields:
            Объекты User
        """
        page = 1
        total_pages = None
        total_users = 0
        processed_users = 0
        
        self.log_info("Начало получения пользователей из API")
        
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
            transient=False
        ) as progress:
            
            task = progress.add_task("Загрузка пользователей...", total=None)
            
            while True:
                try:
                    # Получаем страницу данных
                    data = await self.get_users_page(page)
                    
                    # Обновляем информацию о пагинации
                    if total_pages is None:
                        total_pages = data.get('pages', 1)
                        total_users = data.get('total', 0)
                        progress.update(task, total=total_users)
                        self.log_info(f"Всего пользователей: {total_users}, страниц: {total_pages}")
                    
                    users_data = data.get('users', [])
                    
                    # Обрабатываем пользователей на текущей странице
                    for user_data in users_data:
                        user = User.from_api_response(user_data)
                        
                        # Исключаем роботов если нужно
                        if exclude_robots and user.is_robot:
                            self.log_debug(f"Пропускаем робота: {user.nickname}")
                            continue
                        
                        processed_users += 1
                        progress.update(task, advance=1, 
                                      description=f"Загружено пользователей: {processed_users}")
                        
                        yield user
                    
                    self.log_debug(f"Обработана страница {page}/{total_pages}")
                    
                    # Проверяем, есть ли еще страницы
                    if page >= total_pages:
                        break
                    
                    page += 1
                    
                except YandexAPIError as e:
                    self.log_error(f"Ошибка получения страницы {page}: {e.message}")
                    console.print(f"[red]Ошибка получения данных со страницы {page}: {e.message}[/red]")
                    break
                except Exception as e:
                    self.log_error(f"Неожиданная ошибка на странице {page}: {str(e)}", exc_info=True)
                    console.print(f"[red]Неожиданная ошибка на странице {page}: {str(e)}[/red]")
                    break
            
            progress.update(task, description=f"Завершено. Обработано пользователей: {processed_users}")
        
        self.log_info(f"Завершено получение пользователей. Обработано: {processed_users}")
    
    async def test_connection(self) -> bool:
        """
        Тестирует соединение с API.
        
        Returns:
            True если соединение успешно, False иначе
        """
        try:
            self.log_info("Тестирование соединения с API")
            data = await self.get_users_page(1)
            
            # Проверяем, что получили корректный ответ
            if 'users' in data and 'total' in data:
                total_users = data.get('total', 0)
                self.log_info(f"Соединение успешно. Найдено пользователей: {total_users}")
                return True
            else:
                self.log_error("Некорректный ответ API при тестировании")
                return False
                
        except YandexAPIError as e:
            self.log_error(f"Ошибка тестирования соединения: {e.message}")
            console.print(f"[red]Ошибка подключения к API: {e.message}[/red]")
            return False
        except Exception as e:
            self.log_error(f"Неожиданная ошибка при тестировании: {str(e)}", exc_info=True)
            console.print(f"[red]Неожиданная ошибка: {str(e)}[/red]")
            return False
