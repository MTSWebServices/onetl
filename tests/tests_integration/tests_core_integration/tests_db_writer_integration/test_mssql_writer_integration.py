import pytest

from onetl.connection import MSSQL
from onetl.db import DBWriter

pytestmark = pytest.mark.mssql


@pytest.mark.parametrize("bulk_copy", ["true", "false"])
def test_mssql_writer(spark, processing, prepare_schema_table, bulk_copy):
    df = processing.create_spark_df(spark=spark)

    mssql = MSSQL(
        host=processing.host,
        port=processing.port,
        user=processing.user,
        password=processing.password,
        database=processing.database,
        spark=spark,
        extra={"trustServerCertificate": "true", "useBulkCopyForBatchInsert": bulk_copy},
    )

    writer = DBWriter(
        connection=mssql,
        target=prepare_schema_table.full_name,
    )
    writer.run(df)

    processing.assert_equal_df(
        schema=prepare_schema_table.schema,
        table=prepare_schema_table.table,
        df=df,
        order_by="id_int",
    )
