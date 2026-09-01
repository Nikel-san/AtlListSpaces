# AtlListSpaces

A Python CLI script to list Jira projects or Confluence spaces from an Atlassian Cloud site and export them to a CSV file.

## Description

`AtlListSpaces.py` connects to a specified Atlassian Cloud site and generates a CSV file containing all Jira projects or Confluence spaces, including project/space name, key, owner/lead, and last activity date.

This tool supports:
- **Jira**: Lists all projects with project name, key, project lead, and last issue update date
- **Confluence**: Lists all spaces with space name, key, space owner, and last content update date
- Automatic pagination handling for large result sets
- Colored console output for better readability
- Flexible output file naming

## CLI Options

| Option | Short | Type | Required | Description | Fallback |
|--------|-------|------|----------|-------------|----------|
| `--type` | `-t` | `jira` \| `confluence` | **Yes** | Type of items to list | None |
| `--site` | `-s` | string | No | Atlassian Cloud site URL or hostname | `ATLASSIAN_SITE` |
| `--email` | `-e` | string | No | Atlassian account email for API auth | `JIRA_EMAIL` |
| `--token` | `-p` | string | No | Atlassian API token (PAT) | `JIRA_PAT` |
| `--out` | `-f` | string | No | Output CSV file path | Auto-generated: `list_spaces_<type>_<site>_<UTC timestamp>.csv` |

**Resolution priority:** CLI arguments > Environment variables > Exit with error code 1

## Environment Variables

- **`ATLASSIAN_SITE`** — Atlassian Cloud site URL or hostname (e.g., `your-site` or `https://your-site.atlassian.net`)
- **`JIRA_EMAIL`** — Atlassian user email for API authentication
- **`JIRA_PAT`** — Atlassian API token (personal access token)

If CLI arguments are not provided, the script uses environment variables. If neither CLI args nor env vars are provided, the script exits with code 1 and an error message.

## Installation

1. Clone the repository:
   ```bash
   git clone https://github.com/Nikel-san/AtlListSpaces.git
   cd AtlListSpaces
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

## Usage

### List Jira Projects

Using CLI arguments:
```bash
python AtlListSpaces.py --type jira --site your-site --email user@example.com --token your_api_token
```

Using environment variables:
```bash
export ATLASSIAN_SITE=your-site
export JIRA_EMAIL=user@example.com
export JIRA_PAT=your_api_token
python AtlListSpaces.py --type jira
```

### Testing Domain Handling

The script includes a self-test function to validate domain normalization logic:

```bash
python AtlListSpaces.py --test
```

This tests the following domain handling scenarios:
- **Subdomain prefix only**: `myorg` → `https://myorg.atlassian.net`
- **Custom domain**: `sencha.jira.com` → `https://sencha.jira.com`
- **Generic domain**: `example.com` → `https://example.com`
- **HTTPS URL with custom domain**: `https://sencha.jira.com` → `https://sencha.jira.com`
- **HTTP URL (auto-converted)**: `http://sencha.jira.com` → `https://sencha.jira.com`
- **Atlassian Cloud URL**: `https://myorg.atlassian.net` → `https://myorg.atlassian.net` (unchanged)

### List Confluence Spaces

Using CLI arguments:
```bash
python AtlListSpaces.py --type confluence --site your-site --email user@example.com --token your_api_token --out spaces.csv
```

Using environment variables:
```bash
export ATLASSIAN_SITE=your-site
export JIRA_EMAIL=user@example.com
export JIRA_PAT=your_api_token
python AtlListSpaces.py --type confluence --out spaces.csv
```

### Output File

If `--out` / `-f` is not specified, the script auto-generates a filename with the pattern:
```
list_spaces_<type>_<site>_<UTC timestamp>.csv
```

Example: `list_spaces_jira_your-site_20260814_154230.csv`

## CSV Output Format

The CSV file contains the following columns:

| Column | Description |
|--------|-------------|
| **Space Name** | Jira project name or Confluence space name |
| **Space Key** | Jira project key or Confluence space key |
| **Owner** | Jira project lead display name or Confluence space owner display name |
| **Last Access Date** | Last issue update date (Jira) or last content update date (Confluence) in ISO 8601 format |

Example CSV output:
```csv
Space Name,Space Key,Owner,Last Access Date
Engineering,ENG,Jane Doe,2026-08-14T10:30:00.000Z
IT CloudCoding,ICC,John Smith,2026-08-13T15:45:30.000Z
Operations,OPS,Alice Johnson,2026-08-12T09:15:00.000Z
```

## Requirements

- Python 3.7+
- `requests` library (see `requirements.txt`)
- Valid Atlassian Cloud account with API token access
- Appropriate permissions in Jira/Confluence to view projects/spaces

## Error Handling

The script validates all required arguments and environment variables before making API calls:

- **Missing `--type`**: Exits with code 1 and displays error message
- **Missing `--site` / `ATLASSIAN_SITE`**: Exits with code 1 and displays error message
- **Missing `--email` / `JIRA_EMAIL`**: Exits with code 1 and displays error message
- **Missing `--token` / `JIRA_PAT`**: Exits with code 1 and displays error message
- **Invalid `--type`** (not `jira` or `confluence`): Exits with code 1 and displays error message
- **API errors**: Displays error message with details and exits with code 1

Console output includes colored messages:
- 🟢 **GREEN**: Success messages
- 🔴 **RED**: Error messages
- 🟡 **YELLOW**: Warning messages
- 🔵 **CYAN**: Informational messages

## Development

To run the script in development mode with Python path debugging:

```bash
python -u AtlListSpaces.py --type jira --site your-site
```

## License

See the LICENSE file for details.