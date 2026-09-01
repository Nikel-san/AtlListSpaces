#!/usr/bin/env python3
"""
AtlListSpaces - CLI script to list Jira projects or Confluence spaces to CSV.

Lists either Jira projects or Confluence spaces from a specified Atlassian Cloud site
and outputs the results to a CSV file with columns: Space Name, Space Key, Owner, Last Access Date.
"""

import argparse
import csv
import os
import sys
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any
import requests
from requests.auth import HTTPBasicAuth


# ANSI Color codes
class Color:
    GREEN = "\033[92m"
    RED = "\033[91m"
    YELLOW = "\033[93m"
    CYAN = "\033[96m"
    RESET = "\033[0m"


def colored(text: str, color: str) -> str:
    """Return colored text for console output."""
    return f"{color}{text}{Color.RESET}"


def validate_environment() -> tuple[str, str, str, str]:
    """
    Validate and retrieve required environment variables and CLI arguments.
    
    Returns:
        Tuple of (site, email, token, list_type)
    
    Raises:
        SystemExit: If required arguments are missing
    """
    parser = argparse.ArgumentParser(
        description="List Jira projects or Confluence spaces to CSV",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    %(prog)s --type jira --site your-site
    %(prog)s -t confluence -s your-site -e user@example.com -p token123 -f output.csv
  
Environment variables (used as fallbacks):
  ATLASSIAN_SITE - Atlassian Cloud site URL or hostname
  JIRA_EMAIL - Atlassian user email for API authentication
  JIRA_PAT - Atlassian API token
        """
    )
    
    parser.add_argument(
        "--type", "-t",
        required=True,
        choices=["jira", "confluence"],
        help="What to list: 'jira' for projects or 'confluence' for spaces"
    )
    parser.add_argument(
        "--site", "-s",
        help="Atlassian Cloud site URL or hostname (fallback: ATLASSIAN_SITE env var)"
    )
    parser.add_argument(
        "--email", "-e",
        help="Atlassian account email for API authentication (fallback: JIRA_EMAIL env var)"
    )
    parser.add_argument(
        "--token", "-p",
        help="Atlassian API token (fallback: JIRA_PAT env var)"
    )
    parser.add_argument(
        "--out", "-f",
        help="Output CSV file path (default: auto-generated)"
    )
    
    args = parser.parse_args()
    
    # Resolve site
    site = args.site or os.getenv("ATLASSIAN_SITE")
    if not site:
        print(colored("ERROR: --site / -s or ATLASSIAN_SITE environment variable is required", Color.RED))
        sys.exit(1)
    
    # Normalize site URL
    if not site.startswith(("http://", "https://")):
        # Check if it's already a full domain (contains dots) or is a custom domain
        if "." in site:
            # It's already a full domain (e.g., sencha.jira.com, example.com)
            site = f"https://{site}"
        else:
            # It's just a subdomain prefix (e.g., myorg) - append .atlassian.net
            site = f"https://{site}.atlassian.net"
    elif site.startswith("http://"):
        # Ensure https
        site = site.replace("http://", "https://", 1)
    
    # Resolve email
    email = args.email or os.getenv("JIRA_EMAIL")
    if not email:
        print(colored("ERROR: --email / -e or JIRA_EMAIL environment variable is required", Color.RED))
        sys.exit(1)
    
    # Resolve token
    token = args.token or os.getenv("JIRA_PAT")
    if not token:
        print(colored("ERROR: --token / -p or JIRA_PAT environment variable is required", Color.RED))
        sys.exit(1)
    
    return site, email, token, args.type, args.out


def get_site_hostname(site_url: str) -> str:
    """Extract hostname from site URL."""
    return site_url.replace("https://", "").replace("http://", "").replace(".atlassian.net", "")


def get_jira_project_last_issue_update(base_url: str, project_key: str, auth: HTTPBasicAuth) -> str:
    """
    Get the last issue update date for a Jira project.
    
    Args:
        base_url: Jira API base URL
        project_key: Project key
        auth: HTTP Basic Auth object
    
    Returns:
        Last update date string (ISO format) or empty string
    """
    try:
        # Query latest issue in project, ordered by updated date descending
        jql = f'project = "{project_key}" ORDER BY updated DESC'
        response = requests.post(
            f"{base_url}/search/jql",
            json={
                "jql": jql,
                "maxResults": 1,
                "fields": ["updated"],
            },
            auth=auth,
            timeout=10,
        )
        if response.status_code == 410:
            return ""

        response.raise_for_status()
        data = response.json()
        
        issues = data.get("issues", [])
        if issues:
            updated = issues[0].get("fields", {}).get("updated", "")
            return updated[:10] if updated else ""
        return ""
    except requests.exceptions.RequestException:
        return ""


def fetch_jira_projects(site_url: str, email: str, token: str) -> List[Dict[str, Any]]:
    """
    Fetch all Jira projects from the site.
    
    Args:
        site_url: Jira site URL
        email: API email
        token: API token
    
    Returns:
        List of project dictionaries
    """
    projects = []
    start_at = 0
    max_results = 50
    
    auth = HTTPBasicAuth(email, token)
    base_url = f"{site_url}/rest/api/3"
    
    print(colored(f"Fetching Jira projects from {site_url}...", Color.CYAN))
    
    while True:
        url = f"{base_url}/project/search?startAt={start_at}&maxResults={max_results}&expand=lead"
        try:
            response = requests.get(url, auth=auth, timeout=10)
            response.raise_for_status()
            data = response.json()
            
            values = data.get("values", [])
            if not values:
                break
            
            for project in values:
                # Fetch the actual last issue update date for this project
                last_update = get_jira_project_last_issue_update(base_url, project.get("key", ""), auth)
                
                projects.append({
                    "name": project.get("name", ""),
                    "key": project.get("key", ""),
                    "lead": project.get("lead", {}).get("displayName", "Unknown"),
                    "updated": last_update
                })
            
            # Check if there are more results
            if not data.get("isLast", True):
                start_at += max_results
            else:
                break
                
        except requests.exceptions.RequestException as e:
            print(colored(f"ERROR fetching Jira projects: {e}", Color.RED))
            sys.exit(1)
    
    print(colored(f"✓ Found {len(projects)} Jira projects", Color.GREEN))
    return projects


def get_space_owner(base_url: str, space_key: str, auth: HTTPBasicAuth) -> str:
    """
    Resolve the owner/creator of a Confluence space.
    
    Attempts v2 API first (authorId), falls back to fetching space homepage creator.
    
    Args:
        base_url: Confluence API base URL (v1)
        space_key: Space key
        auth: HTTP Basic Auth object
    
    Returns:
        Display name of space owner or "Unknown"
    """
    try:
        # Try v2 API first for space details with authorId
        # Note: v2 API /spaces/{id} requires numeric space ID, so use query param filter instead
        site_url = base_url.replace("/wiki/rest/api", "")
        v2_url = f"{site_url}/wiki/api/v2/spaces?keys={space_key}"
        response = requests.get(v2_url, auth=auth, timeout=10)
        if response.status_code == 200:
            data = response.json()
            results = data.get("results", [])
            if results and "authorId" in results[0]:
                # Fetch user details from authorId using correct API endpoint
                user_url = f"{site_url}/rest/api/3/user?accountId={results[0]['authorId']}"
                user_response = requests.get(user_url, auth=auth, timeout=10)
                if user_response.status_code == 200:
                    return user_response.json().get("displayName", "Unknown")
    except requests.exceptions.RequestException:
        pass
    
    # Fallback: fetch space homepage and get its creator
    try:
        url = f"{base_url}/space/{space_key}?expand=homepage.history.createdBy"
        response = requests.get(url, auth=auth, timeout=10)
        if response.status_code == 200:
            data = response.json()
            homepage = data.get("homepage", {})
            if "history" in homepage:
                created_by = homepage["history"].get("createdBy", {})
                return created_by.get("displayName", "Unknown")
    except requests.exceptions.RequestException:
        pass
    
    return "Unknown"


def fetch_confluence_spaces(site_url: str, email: str, token: str) -> List[Dict[str, Any]]:
    """
    Fetch all Confluence spaces from the site.
    
    Args:
        site_url: Confluence site URL
        email: API email
        token: API token
    
    Returns:
        List of space dictionaries with owner and last update info
    """
    spaces = []
    start = 0
    limit = 25
    
    auth = HTTPBasicAuth(email, token)
    base_url = f"{site_url}/wiki/rest/api"
    
    print(colored(f"Fetching Confluence spaces from {site_url}...", Color.CYAN))
    
    while True:
        url = f"{base_url}/space?start={start}&limit={limit}&type=global&expand=description.plain"
        try:
            response = requests.get(url, auth=auth, timeout=10)
            response.raise_for_status()
            data = response.json()
            
            results = data.get("results", [])
            if not results:
                break
            
            for space in results:
                # Resolve space owner using improved method
                owner = get_space_owner(base_url, space.get("key", ""), auth)
                
                # Fetch latest activity for this space
                last_update = get_space_last_update(base_url, space.get("key", ""), auth)
                
                spaces.append({
                    "name": space.get("name", ""),
                    "key": space.get("key", ""),
                    "lead": owner,
                    "updated": last_update
                })
            
            # Check if there are more results
            if len(results) < limit:
                break
            start += limit
                
        except requests.exceptions.RequestException as e:
            print(colored(f"ERROR fetching Confluence spaces: {e}", Color.RED))
            sys.exit(1)
    
    print(colored(f"✓ Found {len(spaces)} Confluence spaces", Color.GREEN))
    return spaces


def get_space_last_update(base_url: str, space_key: str, auth: HTTPBasicAuth) -> str:
    """
    Get the last update date for a Confluence space by querying latest content via CQL.
    
    Uses CQL search to query both pages and blog posts in a single request, ordered by lastModified DESC.
    
    Args:
        base_url: Confluence API base URL
        space_key: Space key
        auth: HTTP Basic Auth object
    
    Returns:
        Last update date string (ISO format) or empty string
    """
    try:
        # Use CQL search to query both pages and blog posts in a single query
        # CQL is more reliable for ordering than the orderby parameter on content endpoint
        cql = f'space="{space_key}" AND type in (page,blogpost) ORDER BY lastModified DESC'
        url = f"{base_url}/content/search?cql={cql}&limit=1&expand=version"
        response = requests.get(url, auth=auth, timeout=10)
        response.raise_for_status()
        data = response.json()
        
        results = data.get("results", [])
        if results:
            version = results[0].get("version", {})
            return version.get("when", "")
    except requests.exceptions.RequestException:
        pass
    
    return ""


def generate_output_filename(list_type: str, site: str) -> str:
    """
    Generate output filename with pattern: list_spaces_<type>_<site>_<UTC timestamp>.csv
    
    Args:
        list_type: Type of listing ('jira' or 'confluence')
        site: Site hostname
    
    Returns:
        Filename string
    """
    hostname = get_site_hostname(site)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    return f"list_spaces_{list_type}_{hostname}_{timestamp}.csv"


def write_csv(items: List[Dict[str, Any]], output_file: str, list_type: str) -> None:
    """
    Write items to CSV file.
    
    Args:
        items: List of item dictionaries
        output_file: Output file path
        list_type: Type of listing for headers
    """
    fieldnames = ["Space Name", "Space Key", "Owner", "Last Access Date"]
    
    try:
        with open(output_file, "w", newline="", encoding="utf-8") as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
            
            for item in items:
                writer.writerow({
                    "Space Name": item.get("name", ""),
                    "Space Key": item.get("key", ""),
                    "Owner": item.get("lead", ""),
                    "Last Access Date": item.get("updated", "")
                })
        
        print(colored(f"✓ CSV file written to: {output_file}", Color.GREEN))
        print(colored(f"  Total items: {len(items)}", Color.GREEN))
    except IOError as e:
        print(colored(f"ERROR writing CSV file: {e}", Color.RED))
        sys.exit(1)


def main() -> None:
    """Main entry point."""
    site, email, token, list_type, output_file = validate_environment()
    
    # Generate output filename if not provided
    if not output_file:
        output_file = generate_output_filename(list_type, site)
    
    # Fetch data based on type
    if list_type == "jira":
        items = fetch_jira_projects(site, email, token)
    else:  # confluence
        items = fetch_confluence_spaces(site, email, token)
    
    # Write to CSV
    write_csv(items, output_file, list_type)
    
    print(colored(f"\n✓ Successfully completed {list_type.upper()} listing", Color.GREEN))


def test_domain_normalization() -> None:
    """
    Self-test function to validate domain normalization logic.
    Tests various input formats to ensure correct handling of custom domains.
    """
    test_cases = [
        # (input, expected_output)
        ("myorg", "https://myorg.atlassian.net"),
        ("sencha.jira.com", "https://sencha.jira.com"),
        ("example.com", "https://example.com"),
        ("https://sencha.jira.com", "https://sencha.jira.com"),
        ("http://sencha.jira.com", "https://sencha.jira.com"),
        ("https://myorg.atlassian.net", "https://myorg.atlassian.net"),
        ("http://myorg.atlassian.net", "https://myorg.atlassian.net"),
    ]
    
    print(colored("\n=== Domain Normalization Self-Test ===", Color.CYAN))
    all_passed = True
    
    for input_site, expected in test_cases:
        # Simulate the normalization logic
        site = input_site
        if not site.startswith(("http://", "https://")):
            if "." in site:
                site = f"https://{site}"
            else:
                site = f"https://{site}.atlassian.net"
        elif site.startswith("http://"):
            site = site.replace("http://", "https://", 1)
        
        passed = site == expected
        status = colored("✓ PASS", Color.GREEN) if passed else colored("✗ FAIL", Color.RED)
        print(f"{status}: {input_site:40} → {site:40} (expected: {expected})")
        
        if not passed:
            all_passed = False
    
    result_msg = colored("\n✓ All tests passed!", Color.GREEN) if all_passed else colored("\n✗ Some tests failed!", Color.RED)
    print(result_msg)
    
    return all_passed


if __name__ == "__main__":
    # Run self-test if --test argument is provided
    if "--test" in sys.argv:
        success = test_domain_normalization()
        sys.exit(0 if success else 1)
    
    main()
