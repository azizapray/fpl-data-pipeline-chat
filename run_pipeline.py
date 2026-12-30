import sys

from ingest_raw_api import fetch_data, save_raw_response
from pipeline_logging import finish_pipeline_run, start_pipeline_run
from transform import transform
from validate_data import validate_data


def run_pipeline():
    print("=" * 50)
    print("FPL DATA PIPELINE")
    print("=" * 50)

    run_id, started_at = start_pipeline_run(
        metadata={"pipeline": "fpl_data_pipeline", "version": "V3"}
    )
    print(f"Pipeline run ID: {run_id}")

    response_id = None
    current_stage = "ingestion"

    try:
        # STEP 1: INGESTION
        print("\n[STEP 1/3] INGESTION")

        payload = fetch_data()
        response_id = save_raw_response(payload)

        print("API request successful.")
        print(f"Raw response saved. ID: {response_id}")

        # STEP 2: TRANSFORMATION
        current_stage = "transformation"
        print("\n[STEP 2/3] TRANSFORMATION")
        transform(response_id)

        # STEP 3: VALIDATION
        current_stage = "validation"
        print("\n[STEP 3/3] DATA QUALITY VALIDATION")
        validation_result = validate_data(response_id)

        if validation_result != 0:
            raise RuntimeError("Data quality validation failed.")

        duration_ms = finish_pipeline_run(
            run_id=run_id,
            status="SUCCESS",
            started_at=started_at,
            raw_response_id=response_id,
            metadata={"completed_stage": "validation"},
        )

        print("\n" + "=" * 50)
        print("PIPELINE COMPLETED SUCCESSFULLY")
        print(f"Pipeline run ID: {run_id}")
        print(f"Raw response ID: {response_id}")
        print(f"Duration: {duration_ms} ms")
        print("=" * 50)

    except Exception as error:
        print(f"\nPIPELINE FAILED: {error}")
        try:
            duration_ms = finish_pipeline_run(
                run_id=run_id,
                status="FAILED",
                started_at=started_at,
                raw_response_id=response_id,
                error=error,
                metadata={"failed_stage": current_stage},
            )
            print(f"Failure recorded. Run ID: {run_id}; duration: {duration_ms} ms")
        except Exception as logging_error:
            print(f"Could not finalize pipeline log: {logging_error}")
        raise


def main():
    try:
        run_pipeline()
    except Exception:
        sys.exit(1)

    sys.exit(0)


if __name__ == "__main__":
    main()
