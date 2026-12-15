#!/usr/bin/env python3
"""Check or apply the local Suitemod PHP policy without changing server defaults."""
import argparse
import json
import os
from collections import Counter
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


LOCAL = build_opener(ProxyHandler({}), NoRedirect())
NAME = 'Suitemod PHP'
PARENT = 'Sonar way comprehensive'
# Only exclude maintainability rules. A reclassification requires review.
EXCLUSIONS = {
    'Pint owns whitespace, braces, modifiers, PHP tags and keyword spelling':
        '105 1109 1124 113 1131 121 1757 1765 1766 1780 1781 1793',
    'Prefer explicit validation, early returns and strict handling of zero':
        '1142 1155 1488',
    'PHPStan owns unused private properties and methods':
        '1068 1144',
    'PHPUnit names describe behavior and may use underscores':
        '100',
    'Keep explicit ASCII ranges in validation and financial parsers':
        '6353',
    'Track work in the owning backlog, not a second ticket queue':
        '1134 1135',
}
DISABLED = {'php:S' + number for group in EXCLUSIONS.values() for number in group.split()}


def api(path, post=False, **fields):
    token = os.environ.get('SONAR_ADMIN_TOKEN')
    if not token:
        raise SystemExit('Set SONAR_ADMIN_TOKEN for this local SonarQube instance.')
    auth = 'Bearer ' + token
    query = urlencode(fields)
    url = 'http://127.0.0.1:9000/api/' + path
    request = Request(url if post else url + '?' + query,
                      data=query.encode() if post else None, headers={'Authorization': auth})
    try:
        with LOCAL.open(request, timeout=30) as response:
            return json.loads(response.read() or '{}')
    except HTTPError as error:
        raise SystemExit(f'{path} failed ({error.code}): {error.read().decode()[:300]}') from error


def profiles(**fields):
    data = api('qualityprofiles/search', language='php', **fields)
    return {item['name']: item for item in data['profiles']}


def active(profile):
    data = api('rules/search', activation='true', qprofile=profile['key'], ps=500)
    rules = {item['key']: item['type'] for item in data['rules']}
    if len(rules) != profile['activeRuleCount']:
        raise SystemExit('Incomplete rule list. Verify the installed analyzer before applying.')
    return rules


def expected(parent):
    if parent.get('php:S1192') != 'CODE_SMELL':
        raise SystemExit('Review the repeated literal rule before changing its threshold.')
    for key in sorted(DISABLED):
        if parent.get(key) != 'CODE_SMELL':
            raise SystemExit(f'{key} is missing or reclassified. Review the policy first.')
    return {key: kind for key, kind in parent.items() if key not in DISABLED}


def literal_threshold(policy):
    data = api('rules/search', qprofile=policy['key'], activation='true',
               rule_key='php:S1192', f='actives')
    active_rule = data['actives']['php:S1192'][0]
    return next(p['value'] for p in active_rule['params'] if p['key'] == 'threshold')


def check(project, apply):
    available = profiles()
    if PARENT not in available:
        raise SystemExit(f'Missing {PARENT}. Check the installed PHP analyzer.')
    parent = available[PARENT]
    target = expected(active(parent))
    current = profiles(project=project)
    policy = available.get(NAME)
    if not policy:
        if not apply:
            raise SystemExit('Suitemod PHP is missing. Run with --apply to create it.')
        api('qualityprofiles/create', True, language='php', name=NAME)
        api('qualityprofiles/change_parent', True, language='php', qualityProfile=NAME,
            parentQualityProfile=PARENT)
        policy = profiles()[NAME]
    if policy.get('parentKey') != parent['key']:
        raise SystemExit('Unexpected profile parent. Check the profile in SonarQube.')
    actual = active(policy)
    drift = {key for key in actual.keys() | target.keys()
             if key not in DISABLED and actual.get(key) != target.get(key)}
    if drift:
        raise SystemExit('Review profile drift: ' + ', '.join(sorted(drift)))
    if apply:
        for rule in sorted(DISABLED.intersection(actual)):
            api('qualityprofiles/deactivate_rule', True, key=policy['key'], rule=rule)
        actual = active(profiles()[NAME])
    if actual != target:
        raise SystemExit('Review profile drift: ' + ', '.join(sorted(actual.keys() ^ target.keys())))
    # Three repetitions often describe the same table alias in separate queries.
    if literal_threshold(policy) != '5':
        if apply:
            api('qualityprofiles/activate_rule', True, key=policy['key'], rule='php:S1192',
                params='threshold=5')
        if not apply or literal_threshold(policy) != '5':
            raise SystemExit('Check the php:S1192 repetition threshold.')
    if apply and NAME not in current:
        api('qualityprofiles/add_project', True, language='php', project=project, qualityProfile=NAME)
        current = profiles(project=project)
    if NAME not in current:
        raise SystemExit(f'{project} does not use {NAME}.')
    print(project, NAME, len(actual), dict(Counter(actual.values())))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('project', help='Existing local SonarQube project key')
    parser.add_argument('--apply', action='store_true', help='Create or reconcile the profile and associate this project')
    options = parser.parse_args()
    check(options.project, options.apply)
