import asyncio
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from sqlalchemy import text

DATABASE_URL = "postgresql+asyncpg://postgres:root@localhost:5432/photocenter"
engine = create_async_engine(DATABASE_URL)
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)

async def seed_extended_data():
    async with AsyncSessionLocal() as session:
        async with session.begin():
            #типы клиентов
            await session.execute(text("""
                INSERT INTO client_types (name, personal_discount) VALUES 
                ('Любитель', 5), 
                ('Профессионал', 15)
                ON CONFLICT (name) DO NOTHING;
            """))

            #персонал главного офиса
            await session.execute(text("""
                INSERT INTO main_office_employees (last_name, first_name, middle_name, phone) VALUES 
                ('Иванов', 'Игорь', 'Петрович', '+79991112233'),
                ('Васильев', 'Сергей', 'Александрович', '+79991112244');
            """))

            #филиалы
            await session.execute(text("""
                INSERT INTO branches (office_employee_id, name, phone) VALUES 
                (1, 'Центральный Производственный Филиал', '+74951112233'),
                (2, 'Северный Технический Филиал', '+74951112255');
            """))

            #персонал филиалов
            await session.execute(text("""
                INSERT INTO branch_employees (branch_id, last_name, first_name, middle_name, phone) VALUES 
                (1, 'Петров', 'Алексей', 'Николаевич', '+79994445566'),
                (1, 'Григорьев', 'Дмитрий', 'Игоревич', '+79994445577'),
                (2, 'Кузнецов', 'Николай', 'Сергеевич', '+79994445588');
            """))

            #киоски
            await session.execute(text("""
                INSERT INTO kiosks (branch_id, name, phone) VALUES 
                (1, 'Киоск Метро Сокол', '+74952223344'),
                (1, 'Киоск ТЦ Авиапарк', '+74952223355'),
                (2, 'Киоск Метро Речной Вокзал', '+74952223366');
            """))

            #персонал киосков
            await session.execute(text("""
                INSERT INTO kiosk_employees (kiosk_id, last_name, first_name, middle_name, phone) VALUES 
                (1, 'Сидорова', 'Анна', 'Сергеевна', '+79997778899'),
                (2, 'Федорова', 'Елена', 'Викторовна', '+79997778811'),
                (3, 'Дмитриева', 'Ольга', 'Михайловна', '+79997778822');
            """))

            #клиентская база (для тестов PyQt5 ЛК)
            await session.execute(text("""
                INSERT INTO clients (client_type_id, last_name, first_name, middle_name, phone) VALUES 
                (1, 'Казаков', 'Даниил', 'Александрович', '+79001234567'), -- Любитель (5%)
                (2, 'Смирнов', 'Артем', 'Павлович', '+79007654321'),       -- Профессионал (15%)
                (1, 'Павлова', 'Мария', 'Никитична', '+79051112233');       -- Любитель (5%)
            """))

            #поставщики
            await session.execute(text("""
                INSERT INTO suppliers (last_name, first_name, middle_name, phone) VALUES 
                ('Рудакова', 'Екатерина', 'Артемовна', '+74951866677'),
                ('Куликов', 'Давид', 'Павлович', '+74959990011');
            """))

            #фототовары
            await session.execute(text("""
                INSERT INTO products (supplier_id, name, price, stock_quantity) VALUES 
                (1, 'Фотоальбом классический А4', 500.00, 15),  -- Есть в наличии
                (1, 'Фоторамка деревянная 10x15', 180.00, 2),   -- На исходе (для проверки триггера снабжения)
                (2, 'Пленка ч/б 35мм (ISO 400)', 850.00, 0),    -- Нет в наличии (проверка пропуска в киоске)
                (2, 'Батарейка CR2032', 100.00, 50);            -- В избытке
            """))

            #расходные материалы
            await session.execute(text("""
                INSERT INTO materials (supplier_id, name, price, stock_quantity) VALUES 
                (1, 'Фотобумага Glossy A4 (200л)', 1200.00, 4), -- Мало на складе
                (1, 'Фотобумага Матовая 10x15', 350.00, 40),
                (2, 'Картридж с краской Cyan XL', 4500.00, 1);  -- Критический остаток
            """))

            #справочник услуг
            await session.execute(text("""
                INSERT INTO services (name, price) VALUES 
                ('Печать фотографии 10x15', 25.00),
                ('Срочное фото на паспорт / визу', 450.00),
                ('Проявка и сканирование фотопленки', 600.00),
                ('Прокат фотокамеры', 1200.00);
            """))

    print("База данных успешно заполнена расширенным набором демонстрационных данных!")


if __name__ == "__main__":
    asyncio.run(seed_extended_data())