"""
CaSSI Supplementary & Telemetry programmatic 
file access & download scripts
"""
import os
from pathlib import Path
from datetime import datetime
import sys
import argparse
import requests

import numpy as np
from pandas import DataFrame


CASSI_URL_SEARCH = "https://mast.stsci.edu/cassi/api/v0.1/roman/search/Eng"
CASSI_URL_DOWNLOAD = "https://mast.stsci.edu/cassi/api/v0.1/roman/retrieve_product"
TIMEOUT = 30 # seconds
RESULT_LIMIT = 50000

def _ensure_datetime(date, hms_tuple=(0,0,0)):
    if date is None:
        return date
    if 'T' in date:
        return date

    dt = datetime.fromisoformat(date)
    dt2 = datetime(dt.year, dt.month, dt.day, *hms_tuple)
    return dt2.strftime("%Y-%m-%dT%H:%M:%S")

def query_cassi(
    ingestion_start_date=None,
    ingestion_end_date=None,
    exp_start_date=None,
    exp_end_date=None,
    filetype=None,
    filename=None,
    limit=RESULT_LIMIT,
    token=None
):
    """
    Query Roman CaSSI API for supplemental and telemetry data and return the response.
    
    Parameters
    ----------
    ingestion_start_date : str or None
        Optional ingestion start date in YYYY-MM-DD[THH:MM:SS] format (24hr)
        
    ingestion_end_date : str or None
        Optional ingestion end date in YYYY-MM-DD[THH:MM:SS] format (24hr)
        Note that omitting a time will default to YYYY-MM-DDT00:00:00.

    exp_start_date : str or None
        Optional exposure start date in YYYY-MM-DD[THH:MM:SS] format (24hr)
        
    exp_end_date : str or None
        Optional exposure end date in YYYY-MM-DD[THH:MM:SS] format (24hr)
        Note that omitting a time will default to YYYY-MM-DDT00:00:00.

    filetype : str or None
        Optional filetype filter constraints (quoted, with commas separating multiple values).
        Defaults to None (no filetype filtering).

    filename : str or None
        Optional filename (e.g., "CGI_00011850") filter constraint 
        (multiple values can be included, but the list must be comma separated and quoted).
        Defaults to None (no filename filtering).
        
    limit : int
        Limit for number of results. Default: 50000.

    token: str
        MAST API token.
        
    Returns
    -------
    results : DataFrame
       DataFrame containing the results from the CaSSI API request.
    """

    headers = {
        "Content-Type": "application/json"
    }
    if token is not None:
        headers.update({"Authorization": f"token {token}"})

    payload = {
        "conditions": [
            {"source": "Eng"},
            {"dataGroup": "Eng"}
        ],
        "limit": limit,
        "select_cols": [
            "fileType", "archiveFileName", "startTime", "endTime", "ingestCompletionDate"
        ]
    }

    if ingestion_start_date or ingestion_end_date:
        if ingestion_start_date and ingestion_end_date:
            ingestion_date_range = f">={ingestion_start_date},<={ingestion_end_date}"
        elif ingestion_start_date:
            ingestion_date_range = f">={ingestion_start_date}"
        else:
            ingestion_date_range = f"<={ingestion_end_date}"

        payload["conditions"].append({"ingestCompletionDate": ingestion_date_range})


    if filetype is not None:
        payload["conditions"].append({"fileType": filetype})

    if filename is not None:
        payload["conditions"].append({"archiveFileName": filename})

    if exp_start_date:
        payload["conditions"].append({"startTime": f">={exp_start_date}"})
    if exp_end_date:
        payload["conditions"].append({"endTime": f"<={exp_end_date}"})

    response = requests.post(
        CASSI_URL_SEARCH,
        headers=headers,
        json=payload,
        timeout=TIMEOUT
    )
    response.raise_for_status()

    # Get data results from the request response
    data = response.json()
    results = DataFrame(data.get("results", []))

    # Presently there are duplicates in the responses; drop these:
    results.drop_duplicates(
        subset=[
            'checksum', 'fileType',
            'ingestCompletionDate', 'archiveFileName',
            'search_key'
        ],
        inplace=True, ignore_index=True
    )

    return results


def download_cassi_files(
    results=None,
    folder="cassi-data",
    token=None):
    """
    Download files to directory
    
    Parameters
    ----------
    results : DataFrame
        Metadata query results
    folder: str
        Directory (relative to cwd) in which to write output files
    token: str
        MAST API token
        
    Returns
    -------
    int
       Success status for each retrieval
    """

    Path(folder).mkdir(exist_ok=True)

    headers = {
        "Content-Type": "application/json"
    }
    if token is not None:
        headers.update({"Authorization": f"token {token}"})

    status = 0

    for ind in range(len(results)):
        row = results.iloc[ind]
        archiveFileName = row["archiveFileName"]

        try:
            response = requests.get(
                f"{CASSI_URL_DOWNLOAD}?product_name={archiveFileName}",
                headers=headers,
                timeout=TIMEOUT
            )
            response.raise_for_status()

            with open(f"{folder}/{row['archiveFileName']}", "wb") as f:
                f.write(response.content)

        except requests.exceptions.HTTPError as e:
            print(f"  ***Error downloading file***: {e}")
            status = 1

    return status

