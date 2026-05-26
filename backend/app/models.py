from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class FilterOperator(str, Enum):
    contains = "contains"
    equals = "equals"
    starts_with = "starts_with"
    ends_with = "ends_with"
    regex = "regex"
    not_empty = "not_empty"


class ColumnFilter(BaseModel):
    column: str = Field(min_length=1)
    operator: FilterOperator = FilterOperator.contains
    value: str | None = None
    case_sensitive: bool = False

    @field_validator("value")
    @classmethod
    def require_value_for_text_operators(cls, value: str | None, info):
        operator = info.data.get("operator")
        if operator != FilterOperator.not_empty and (value is None or value == ""):
            raise ValueError("value is required unless operator is not_empty")
        return value


class ExtractionSpec(BaseModel):
    selected_columns: list[str] = Field(min_length=1)
    filters: list[ColumnFilter] = Field(default_factory=list)
    sheet_names: list[str] = Field(default_factory=list)
    header_row: int = Field(default=1, ge=1)
    missing_column_policy: Literal["skip_sheet", "fail"] = "skip_sheet"


class SheetHeaderInfo(BaseModel):
    file_name: str
    sheet_name: str
    columns: list[str]
    selected_as_data_sheet: bool


class ColumnDiscoveryResponse(BaseModel):
    columns: list[str]
    data_sheets: list[SheetHeaderInfo]
    ignored_sheets: list[SheetHeaderInfo]


class JobStatus(BaseModel):
    id: str
    status: Literal["queued", "running", "completed", "failed"]
    progress: float = 0
    message: str = ""
    output_file: str | None = None
    download_filename: str | None = None
    rows_written: int = 0
    sheets_scanned: int = 0
