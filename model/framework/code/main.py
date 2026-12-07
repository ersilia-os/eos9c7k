from bs4 import BeautifulSoup
import requests
import csv
import sys
import time
import urllib

# Input Parameters
input_file = open(sys.argv[1], 'r')
Lines = input_file.readlines()[1:]
fp     = 'ECfp4'
db     = 'ChEMBL17_DrugBank17_UNPD17'
nnc    = 100

# Robustness of the remote service calls
TIMEOUT = 60       # seconds per request
RETRIES = 4        # attempts per molecule
BACKOFF = 5        # seconds, multiplied by the attempt number


def query_service(input_smiles):
    """Return a list of (smiles, similarity) or None if the service did not answer properly."""
    url_encoded_smiles = urllib.parse.quote(input_smiles)
    url = 'https://gdb-chembl-simsearch.gdb.tools/search?smi=' + url_encoded_smiles + '&fp=' + fp + '&db=' + db + '&nnc=' + str(nnc)
    for attempt in range(RETRIES):
        try:
            r = requests.get(url, timeout=TIMEOUT)
            if r.status_code == 200:
                soup = BeautifulSoup(r.text, features='html.parser')
                results = soup.find_all('script')
                T = str(results[-1]).splitlines()
                T = [i for i in T if not ('molData+' not in i)]
                del T[0]  # first row is input SMILE
                paired = []
                for i in T:
                    x = i.split('+\"')
                    x1 = x[1].split(" ")
                    paired.append((x1[0].strip(' '), float(x[3].strip('\"'))))
                return paired
        except (requests.RequestException, IndexError, ValueError):
            pass
        if attempt < RETRIES - 1:
            time.sleep(BACKOFF * (attempt + 1))
    return None


header = [f"smi_{i:02}" for i in range(nnc)]
with open(sys.argv[2], 'w') as f:
    writer = csv.writer(f)
    writer.writerow(header)
    for input_smiles in Lines:
        input_smiles = input_smiles.strip()
        paired = query_service(input_smiles)
        if paired is None:
            # the service failed repeatedly for this molecule: empty row instead of losing the whole batch
            print("eos9c7k: no valid answer from the service for", input_smiles, file=sys.stderr)
            paired = []
        paired.sort(key=lambda x: (-x[1], x[0]))
        sorted_smiles_list = [smi for smi, _ in paired][:nnc]
        sorted_smiles_list += [""] * (nnc - len(sorted_smiles_list))
        writer.writerow(sorted_smiles_list)
        f.flush()  # keep partial results if the job is interrupted
