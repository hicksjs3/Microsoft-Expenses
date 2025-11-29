"""
Collect Teams PSTN call records from Microsoft Graph API.
"""

import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Dict, Any, Optional
import pandas as pd
import requests
from loguru import logger

from infra.auth_helper import AuthHelper
from infra.config_loader import load_config


class TeamsCallRecordsCollector:
    """Collects Teams PSTN call records."""
    
    def __init__(self, config_path: Optional[str] = None):
        """Initialize with configuration."""
        self.config = load_config(config_path)
        self.auth_helper = AuthHelper(config_path)
        self.graph_base_url = "https://graph.microsoft.com/v1.0"
        self.token = None
        
    def _get_token(self) -> str:
        """Get and cache access token."""
        if not self.token:
            self.token = self.auth_helper.get_graph_token()
        return self.token
    
    def _make_graph_request(self, endpoint: str, params: Optional[Dict] = None) -> Dict[str, Any]:
        """Make a request to Microsoft Graph API."""
        token = self._get_token()
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }
        
        url = f"{self.graph_base_url}/{endpoint}"
        
        try:
            response = requests.get(url, headers=headers, params=params)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.HTTPError as e:
            logger.error(f"Graph API error for {endpoint}: {e}")
            if e.response.status_code == 429:
                retry_after = int(e.response.headers.get('Retry-After', 60))
                logger.warning(f"Rate limited. Waiting {retry_after} seconds...")
                import time
                time.sleep(retry_after)
                return self._make_graph_request(endpoint, params)
            raise
    
    def collect_call_records(self, start_date: Optional[datetime] = None, 
                            end_date: Optional[datetime] = None,
                            output_path: Optional[str] = None) -> pd.DataFrame:
        """Collect Teams call records for the specified date range."""
        if start_date is None:
            start_date = datetime.now() - timedelta(days=30)
        if end_date is None:
            end_date = datetime.now()
        
        logger.info(f"Collecting Teams call records from {start_date.date()} to {end_date.date()}")
        
        endpoint = "communications/callRecords"
        
        # Filter by date range
        filter_param = f"startDateTime ge {start_date.isoformat()}Z and startDateTime le {end_date.isoformat()}Z"
        params = {
            "$filter": filter_param,
            "$top": 1000  # Adjust as needed
        }
        
        all_records = []
        
        try:
            while True:
                response_data = self._make_graph_request(endpoint, params)
                records = response_data.get('value', [])
                
                if not records:
                    break
                
                all_records.extend(records)
                
                # Check for next page
                next_link = response_data.get('@odata.nextLink')
                if not next_link:
                    break
                
                # Extract skip token for next request
                if '$skiptoken' in next_link:
                    import urllib.parse
                    parsed = urllib.parse.urlparse(next_link)
                    skip_token = urllib.parse.parse_qs(parsed.query).get('$skiptoken', [None])[0]
                    params['$skiptoken'] = skip_token
                else:
                    break
            
            # Process records into dataframe
            processed_records = []
            for record in all_records:
                call_id = record.get('id', '')
                start_time = record.get('startDateTime', '')
                duration = record.get('duration', 0)  # Duration in seconds
                
                # Extract caller and callee
                caller = record.get('caller', {})
                callee = record.get('callee', {})
                
                caller_identity = caller.get('identity', {}) if caller else {}
                callee_identity = callee.get('identity', {}) if callee else {}
                
                caller_value = caller_identity.get('user', {}).get('id', '') or caller_identity.get('phone', {}).get('number', '')
                callee_value = callee_identity.get('user', {}).get('id', '') or callee_identity.get('phone', {}).get('number', '')
                
                # Determine if PSTN call
                is_pstn = (
                    caller_identity.get('phone') is not None or
                    callee_identity.get('phone') is not None
                )
                
                # Get modality (audio/video)
                modalities = record.get('modalities', [])
                modality = modalities[0] if modalities else 'audio'
                
                processed_records.append({
                    'CallId': call_id,
                    'Caller': caller_value,
                    'Callee': callee_value,
                    'StartTime': start_time,
                    'DurationMinutes': duration / 60 if duration else 0,
                    'Modality': modality,
                    'IsPSTN': is_pstn,
                    'SnapshotDate': datetime.now().date()
                })
            
            df = pd.DataFrame(processed_records)
            
            if output_path:
                output_path = Path(output_path)
                output_path.parent.mkdir(parents=True, exist_ok=True)
                df.to_excel(output_path, index=False, sheet_name='PSTNCallRecords')
                logger.info(f"Saved {len(df)} call records to {output_path}")
            
            return df
            
        except Exception as e:
            logger.error(f"Error collecting call records: {e}")
            return pd.DataFrame()


def main():
    """Main entry point."""
    collector = TeamsCallRecordsCollector()
    df = collector.collect_call_records()
    print(f"Collected {len(df)} call records")
    if len(df) > 0:
        print(df.head())


if __name__ == "__main__":
    main()

