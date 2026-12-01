from __future__ import annotations

import os
from logging import getLogger
from typing import ClassVar
from urllib.parse import quote

import pandas
import pymssql
from pandas.io import sql as psql

from tests.fixtures.processing.base_processing import BaseProcessing

logger = getLogger(__name__)


class MSSQLProcessing(BaseProcessing):
    _column_types_and_names_matching: ClassVar[dict[str, str]] = {
        "id_int": "INT",
        "text_string": "NVARCHAR(50)",
        "hwm_int": "INT",
        "hwm_date": "DATE",
        "hwm_datetime": "DATETIME2",
        "float_value": "FLOAT",
    }

    def __enter__(self):
        self.connection = self.get_conn()
        return self

    def __exit__(self, _exc_type, _exc_value, _traceback):
        self.connection.close()
        return False

    @property
    def user(self) -> str:
        return os.environ["ONETL_MSSQL_USER"]

    @property
    def password(self) -> str:
        return os.environ["ONETL_MSSQL_PASSWORD"]

    @property
    def host(self) -> str:
        return os.environ["ONETL_MSSQL_HOST"]

    @property
    def database(self) -> str:
        return os.environ["ONETL_MSSQL_DATABASE"]

    @property
    def port(self) -> int:
        return int(os.environ["ONETL_MSSQL_PORT"])

    @property
    def schema(self) -> str:
        return os.getenv("ONETL_MSSQL_SCHEMA", "onetl")

    @property
    def url(self) -> str:
        return f"mssql+pymssql://{self.user}:{quote(self.password)}@{self.host}:{self.port}/{self.database}"

    def get_conn(self):
        return pymssql.connect(
            host=self.host,
            port=self.port,
            user=self.user,
            password=self.password,
            database=self.database,
        )

    def create_schema_ddl(
        self,
        schema: str,
    ) -> str:
        return f"""
            IF (NOT EXISTS (SELECT * FROM sys.schemas WHERE name = '{schema}'))
            BEGIN
                EXEC ('CREATE SCHEMA [{schema}]')
            END
        """

    def create_schema(
        self,
        schema: str,
    ) -> None:
        with self.connection.cursor() as cursor:
            cursor.execute(self.create_schema_ddl(schema))

    def create_table(
        self,
        table: str,
        fields: dict[str, str],
        schema: str,
    ) -> None:
        with self.connection.cursor() as cursor:
            cursor.execute(self.create_table_ddl(table, fields, schema))
            self.connection.commit()

    def drop_database(
        self,
        schema: str,
    ) -> None:
        with self.connection.cursor() as cursor:
            cursor.execute(self.drop_database_ddl(schema))
            self.connection.commit()

    def drop_table(
        self,
        table: str,
        schema: str,
    ) -> None:
        with self.connection.cursor() as cursor:
            cursor.execute(self.drop_table_ddl(table, schema))
            self.connection.commit()

    def insert_data(
        self,
        schema: str,
        table: str,
        values: pandas.DataFrame,
    ) -> None:
        # <con> parameter is SQLAlchemy connectable or str
        # A database URI could be provided as as str.
        psql.to_sql(
            frame=values,
            name=table,
            con=self.url,
            index=False,
            schema=schema,
            if_exists="append",
            method="multi",
        )

    def get_expected_dataframe(
        self,
        schema: str,
        table: str,
        order_by: str | None = None,
    ) -> pandas.DataFrame:
        return pandas.read_sql_query(
            self.get_expected_dataframe_ddl(schema, table, order_by) + ";",
            con=self.url,
        )

    def fix_pandas_df(
        self,
        df: pandas.DataFrame,
    ) -> pandas.DataFrame:
        df = super().fix_pandas_df(df)

        for column in df.columns:
            column_name = column.lower()

            if "datetime" in column_name:
                # Datetime type in MSSQL is rounded to 1/3 of millisecond
                df[column] = df[column].dt.floor("s")

        return df
