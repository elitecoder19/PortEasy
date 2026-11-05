
from excel_manager import complete_update
from processor import normalize_schedule


class OutputManager:

    def __init__(self):
        print("PortEasy Output Manager initialized.")
        print("Output mode: Local Excel")

    def update_outputs(self, source_name, df):

        if df is None or df.empty:
            raise ValueError(
                f"No data available for {source_name}"
            )

        df = normalize_schedule(df, source_name)

        print(f"\nSaving {source_name} to Excel...")

        result = complete_update(source_name, df)

        print(f"Successfully saved {source_name} to Excel.")
        return result


output_manager = OutputManager()
