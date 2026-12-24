
import sys

from ingest_raw_api import fetch_data, save_raw_response
from transform import transform
from validate_data import validate_data


def run_pipeline():
    print("=" * 50)
    print("FPL DATA PIPELINE")
    print("=" * 50)

    # STEP 1: INGESTION
    print("\n[STEP 1/3] INGESTION")

    payload = fetch_data()
    response_id = save_raw_response(payload)

    print("API request successful.")
    print(f"Raw response saved. ID: {response_id}")

    # STEP 2: TRANSFORMATION
    print("\n[STEP 2/3] TRANSFORMATION")

    transform(response_id)

    # STEP 3: VALIDATION
    print("\n[STEP 3/3] DATA QUALITY VALIDATION")

    validation_result = validate_data(response_id)

    if validation_result != 0:
        raise RuntimeError("Data quality validation failed.")

    print("\n" + "=" * 50)
    print("PIPELINE COMPLETED SUCCESSFULLY")
    print(f"Raw response ID: {response_id}")
    print("=" * 50)


def main():
    try:
        run_pipeline()
    except Exception as error:
        print(f"\nPIPELINE FAILED: {error}")
        sys.exit(1)

    sys.exit(0)


if __name__ == "__main__":
    main()
