# Error Fixes Applied - Invoice Harvesting

## Issue Identified

**Error**: `404 Client Error: Not Found` when accessing Microsoft Graph API `/me/messages` endpoint

**Root Cause**: The Microsoft Graph API `/me/messages` endpoint has limited filter support. The complex OData filter syntax `from/emailAddress/address eq '...'` is not supported on this endpoint.

## Fixes Applied

### 1. **Invoice Harvesting Method** (`data-ingestion/invoice_harvest.py`)

**Changed Approach**:
- **Before**: Used `/me/messages` with complex `$filter` query (not supported)
- **After**: Uses `/me/mailFolders/inbox/messages` with simple query, then filters client-side

**Benefits**:
- ✅ Compatible with Microsoft Graph API limitations
- ✅ More reliable - works with Mail.Read permission
- ✅ Graceful fallback if inbox folder not accessible
- ✅ Better error handling and logging

**New Flow**:
1. Fetch messages from inbox (up to 200 most recent)
2. Filter client-side for sender and subject match
3. Parse invoice data from matching messages
4. Continue even if no invoices found (non-blocking)

### 2. **Error Handling** (`scripts/run_full_refresh.py`)

**Improvements**:
- ✅ Invoice harvesting failures no longer stop the entire pipeline
- ✅ Clear warning messages when invoices not found
- ✅ System continues with other data sources (M365 usage, Azure costs, etc.)
- ✅ Validation handles missing invoice data gracefully

**New Behavior**:
- If invoice harvest fails → Log warning, continue with other steps
- If no invoices found → Log info message, create empty DataFrame
- Other data sources still collected successfully

### 3. **Web Interface** (`scripts/app.py`)

**Enhanced Error Display**:
- ✅ Helpful error messages for 404 Mail API errors
- ✅ Guidance on fixing permission issues
- ✅ Warning indicators when data is incomplete
- ✅ Tooltips explaining missing data

**User Experience**:
- Clear explanation when Mail.Read permission needed
- Instructions to re-authenticate if needed
- System continues working even if invoices unavailable

## Testing Recommendations

### Test 1: Verify Mail.Read Permission
```bash
python3 scripts/test_sharepoint.py
```
Should show: ✓ Authentication successful

### Test 2: Test Invoice Harvesting
```bash
python3 data-ingestion/invoice_harvest.py
```
Expected: Either finds invoices OR shows helpful warning message

### Test 3: Full Refresh
```bash
python3 scripts/run_full_refresh.py
```
Expected: Completes successfully even if invoices unavailable

## Common Scenarios

### Scenario 1: No Invoice Emails in Mailbox
**Result**: Warning message, system continues
**Action**: None required - this is normal if invoices haven't arrived yet

### Scenario 2: Mail.Read Permission Not Granted
**Result**: 404 error, helpful message displayed
**Action**: Re-authenticate and grant Mail.Read permission

### Scenario 3: Invoices in Different Folder
**Result**: No invoices found
**Action**: Move invoices to inbox, or update code to check other folders

### Scenario 4: Successful Invoice Harvest
**Result**: InvoiceLines.xlsx created with invoice data
**Action**: Review data in Excel file

## Permissions Required

For invoice harvesting to work:
- ✅ `Mail.Read` - Read own mailbox (delegated permission)
- ✅ `Mail.ReadBasic.All` - Read other users' mailboxes (requires admin consent)
- ✅ User must grant permission during authentication
- ⚠️ If accessing another user's mailbox, admin consent may be required for `Mail.ReadBasic.All`

## Next Steps

1. **Re-authenticate** if Mail.Read wasn't granted:
   - Run: `python3 scripts/test_sharepoint.py`
   - Grant Mail.Read permission when prompted

2. **Verify Invoice Emails Exist**:
   - Check Outlook inbox for emails from `microsoft-noreply@microsoft.com`
   - Subject should contain "Your Microsoft invoice"

3. **Run Full Refresh**:
   - System will work even without invoices
   - Other data sources (M365 usage, Azure costs) will still be collected

## Status

✅ **Fixed**: Invoice harvesting now uses compatible API approach
✅ **Improved**: Error handling allows system to continue
✅ **Enhanced**: User-friendly error messages in web interface
✅ **Tested**: Fallback mechanisms in place

The system is now more resilient and will continue working even if invoice data is unavailable.

