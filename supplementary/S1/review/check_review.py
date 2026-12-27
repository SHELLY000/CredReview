"""Recompute first-pass and reconciled agreement from the S1 records (standard library)."""
import csv
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent

def read(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))

def require(test, label):
    if not test:
        raise ValueError(label)

def add(votes, key, person, vote):
    name = person.strip().upper()
    require(name and vote in ('Y','N') and name not in votes, key + ' duplicate or invalid response')
    votes[name] = vote

def original():
    codes = {}
    for prefix, folder in [('M','ibank_minutes'), ('R','ibank_resolutions'), ('B','boj')]:
        path = HERE.parent / 'inputs' / folder
        counts = {}
        for row in read(path / 'motions.csv'):
            key = prefix + '-' + row['motion_id']
            require(key not in codes, key)
            codes[key] = (row['reported'], row['basis'], {})
            counts[key] = int(row['listed'] or 0)
        for row in read(path / 'ballots.csv'):
            key = prefix + '-' + row['motion_id']
            add(codes[key][2], key, row['member'], row['state'])
        for key, n in counts.items():
            require(len(codes[key][2]) == n, key)
    return codes

def reviewer(stage):
    out = {}
    for row in read(HERE / (stage + '.csv')):
        key = row['record_id']
        require(key not in out, key)
        votes = {}
        for side in ['Y','N']:
            for name in row[side].replace(",", " ").split():
                add(votes, key, name, side)
        require((row['basis']=='named') == bool(votes), key)
        out[key] = (row['result'], row['basis'], votes)
    return out

def compare(reference, other):
    require(reference.keys() == other.keys(), 'Record set differs')
    counts = Counter()
    for key, (result, basis, votes) in reference.items():
        res, kind, names = other[key]
        counts['records'] += 1
        counts['outcome_matches'] += result == res
        counts['basis_matches'] += basis == kind
        counts['full_matches'] += reference[key] == other[key]
        counts['s1_votes'] += len(votes)
        counts['review_votes'] += len(names)
        counts['unrecorded'] += len(votes.keys() - names.keys())
        counts['extra'] += len(names.keys() - votes.keys())
        for n in names.keys() & votes.keys():
            counts['same_vote' if votes[n] == names[n] else 'opposite_vote'] += 1
        if reference[key] != other[key]:
            print('  ', key, 'outcome',result,'/',res,'basis',basis,'/',kind,
                  'named votes in S1 / review',len(votes),len(names))
    return counts

if __name__ == '__main__':
    ref = original()
    for row in read(HERE / 'summary.csv'):
        stage = row.pop('stage')
        require(stage in ('first','rechecked'), stage)
        print(stage)
        result = compare(ref, reviewer(stage))
        for field, expected in row.items():
            require(result[field] == int(expected), stage + ' ' + field)
            print('  ',field,result[field])
    print('Both stages reproduce the reported summary.')
