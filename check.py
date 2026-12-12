from server import analyze
handles = {name:input(name+' username (Enter to skip): ').strip() for name in ['codeforces','leetcode']}
try:
    data=analyze(handles)
    for k,h in data['profiles'].items():
        print(k,h, sum(r['platform']==k for r in data['rows']), 'eligible submissions,',len(data['history'][k]),'rated contests')
    for warning in data['warnings']: print(warning)
except (ValueError,OSError) as error:
    print(error)

