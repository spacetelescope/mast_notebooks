"""
This file includes helper functions to connect to the Roman EDB web service and retrieve the data files.
"""

import os
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path


def get_mnemonic_datetimes_from_filename(fname):
    splt = fname.split(".")[0].split('_')
    mnemonic = '_'.join(splt[:-2])
    s_time = datetime.fromisoformat(splt[-2]).isoformat()
    e_time = datetime.fromisoformat(splt[-1]).isoformat()

    return mnemonic, s_time, e_time


def download_edb_datafiles(filenames, folder, token=None):
    '''
    Download filenames to directory
    
    Parameters
    ----------
    filenames : iterable
        List of string-valued file names to contain the desired mnemonic timeseries

    folder: str
        Directory (relative to cwd) in which to write output files

    token : str or None
        MAST API token. Default: None.

    Returns
    -------
    int
       Success status for each mnemonic retrieval
    '''
            
    Path(folder).mkdir(exist_ok=True)

    if token:
        headers = {
            "Authorization": f'token {token}'
        }
    else:
        headers = {}

    urlStr = 'https://mast.stsci.edu/edp/api/v0.1/mnemonics/spa/roman/data?mnemonic={}&s_time={}&e_time={}&result_format=csv' 

    for fname in filenames:
        print(
            f"Downloading File: mast:romanedb/{fname}\n",
            f" To: {folder}/{fname}",
        )
        
        mnemonic, s_time, e_time = get_mnemonic_datetimes_from_filename(fname)
        url = urlStr.format(mnemonic, s_time, e_time)
        req = urllib.request.Request(url, headers=headers)
        
        try:
            # Open the URL with the request object and save to file
            with urllib.request.urlopen(req) as response:
                data = response.read().decode('utf-8')
                with open(f"{folder}/{fname}", "w", encoding='utf-8') as f:
                    f.write(data)
        except urllib.error.URLError:
            print("  ***Error downloading file***")
