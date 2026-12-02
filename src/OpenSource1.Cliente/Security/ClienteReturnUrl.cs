/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
namespace OpenSource1.Cliente.Security;
public static class ClienteReturnUrl
{
    public static string Normalize(string? returnUrl)
    {
        const string home="/cliente/";
        if(string.IsNullOrEmpty(returnUrl)||returnUrl.Length>4096||returnUrl.Contains('#')||returnUrl.Contains('\\')||returnUrl.Any(char.IsControl)) return home;
        var parts=returnUrl.Split('?',2);var path=parts[0];
        if(path=="/cliente") path=home;
        if(!path.StartsWith(home,StringComparison.Ordinal)||path.Contains("//")) return home;
        string decoded;
        try { decoded=Uri.UnescapeDataString(path); } catch(UriFormatException) { return home; }
        if(decoded.Contains('%')||decoded.Contains('\\')||decoded.Any(char.IsControl)||decoded.Contains("//")||!decoded.StartsWith(home,StringComparison.Ordinal)) return home;
        if(path.Contains("%2f",StringComparison.OrdinalIgnoreCase)||path.Contains("%5c",StringComparison.OrdinalIgnoreCase)) return home;
        if(decoded.Split('/').Any(x=>x is "." or "..")) return home;
        if(parts.Length==2)
        {
            var query=Uri.UnescapeDataString(parts[1]);
            if(query.Any(char.IsControl)) return home;
            return decoded+"?"+parts[1];
        }
        return decoded;
    }
}
