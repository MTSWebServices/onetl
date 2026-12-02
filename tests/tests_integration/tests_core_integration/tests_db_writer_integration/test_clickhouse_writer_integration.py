import pytest

from onetl.connection import Clickhouse
from onetl.db import DBWriter

try:
    from pyspark import __version__ as spark_version
except ImportError:
    pytest.skip("Missing pyspark", allow_module_level=True)

pytestmark = pytest.mark.clickhouse


@pytest.mark.parametrize(
    "options",
    [
        {},
        {"if_exists": "append"},
        {"if_exists": "replace_entire_table"},
        {"if_exists": "error"},
        {"if_exists": "ignore"},
    ],
)
def test_clickhouse_writer_target_does_not_exist(spark, processing, get_schema_table, options):
    if spark_version.startswith("4."):
        # java.sql.BatchUpdateException: Code: 60. DB::Exception: Unknown table expression identifier 'onetl.test_master_73837c' in scope SELECT 1 FROM onetl.test_master_73837c WHERE 1 = 0
        # https://github.com/MTSWebServices/spark-dialect-extension/pull/24
        pytest.skip("Spark 4.x doesn't recognize Clickhouse error codes", allow_module_level=True)

    df = processing.create_spark_df(spark=spark)

    clickhouse = Clickhouse(
        host=processing.host,
        port=processing.port,
        user=processing.user,
        password=processing.password,
        database=processing.database,
        spark=spark,
    )

    writer = DBWriter(
        connection=clickhouse,
        target=get_schema_table.full_name,
        options=Clickhouse.WriteOptions(
            createTableOptions="ENGINE = MergeTree() ORDER BY id_int",
            **options,
        ),
    )

    writer.run(df)

    processing.assert_equal_df(
        schema=get_schema_table.schema,
        table=get_schema_table.table,
        df=df,
        order_by="id_int",
    )


def test_clickhouse_writer_if_exists_append(spark, processing, prepare_schema_table):
    df = processing.create_spark_df(spark=spark, min_id=1, max_id=1500)
    df1 = df[df.id_int < 1001]
    df2 = df[df.id_int > 1000]

    clickhouse = Clickhouse(
        host=processing.host,
        port=processing.port,
        user=processing.user,
        password=processing.password,
        database=processing.database,
        spark=spark,
    )

    writer = DBWriter(
        connection=clickhouse,
        target=prepare_schema_table.full_name,
        options=Clickhouse.WriteOptions(if_exists="append"),
    )

    writer.run(df1)
    writer.run(df2)

    processing.assert_equal_df(
        schema=prepare_schema_table.schema,
        table=prepare_schema_table.table,
        df=df,
        order_by="id_int",
    )


def test_clickhouse_writer_if_exists_error(spark, processing, prepare_schema_table):
    from pyspark.sql.utils import AnalysisException

    df = processing.create_spark_df(spark=spark, min_id=1, max_id=1500)

    clickhouse = Clickhouse(
        host=processing.host,
        port=processing.port,
        user=processing.user,
        password=processing.password,
        database=processing.database,
        spark=spark,
    )

    writer = DBWriter(
        connection=clickhouse,
        target=prepare_schema_table.full_name,
        options=Clickhouse.WriteOptions(if_exists="error"),
    )

    with pytest.raises(
        AnalysisException,
        match=f"Table or view '{prepare_schema_table.full_name}' already exists. SaveMode: ErrorIfExists.",
    ):
        writer.run(df)

    empty_df = spark.createDataFrame([], df.schema)

    processing.assert_equal_df(
        schema=prepare_schema_table.schema,
        table=prepare_schema_table.table,
        df=empty_df,
    )


def test_clickhouse_writer_if_exists_ignore(spark, processing, prepare_schema_table):
    df = processing.create_spark_df(spark=spark, min_id=1, max_id=1500)

    clickhouse = Clickhouse(
        host=processing.host,
        port=processing.port,
        user=processing.user,
        password=processing.password,
        database=processing.database,
        spark=spark,
    )

    writer = DBWriter(
        connection=clickhouse,
        target=prepare_schema_table.full_name,
        options=Clickhouse.WriteOptions(if_exists="ignore"),
    )

    writer.run(df)  # The write operation is ignored
    empty_df = spark.createDataFrame([], df.schema)

    processing.assert_equal_df(
        schema=prepare_schema_table.schema,
        table=prepare_schema_table.table,
        df=empty_df,
    )


def test_clickhouse_writer_if_exists_replace_entire_table(spark, processing, prepare_schema_table):
    df = processing.create_spark_df(spark=spark, min_id=1, max_id=1500)
    df1 = df[df.id_int < 1001]
    df2 = df[df.id_int > 1000]

    clickhouse = Clickhouse(
        host=processing.host,
        port=processing.port,
        user=processing.user,
        password=processing.password,
        database=processing.database,
        spark=spark,
    )

    writer = DBWriter(
        connection=clickhouse,
        target=prepare_schema_table.full_name,
        options=Clickhouse.WriteOptions(
            if_exists="replace_entire_table",
            createTableOptions="ENGINE = MergeTree() ORDER BY id_int",
        ),
    )

    writer.run(df1)
    writer.run(df2)

    processing.assert_equal_df(
        schema=prepare_schema_table.schema,
        table=prepare_schema_table.table,
        df=df2,
        order_by="id_int",
    )
