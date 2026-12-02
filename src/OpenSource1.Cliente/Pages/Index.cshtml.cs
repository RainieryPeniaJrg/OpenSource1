/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.RazorPages;
using Microsoft.AspNetCore.WebUtilities;
using OpenSource1.Cliente.Security;
using OpenSource1.Cliente.Services;
namespace OpenSource1.Cliente.Pages;
public sealed class IndexModel(ClienteAccess access,ClienteApiClient api):PageModel
{
    [BindProperty(SupportsGet=true)] public ClienteFiltro Filtro {get;set;}=new();
    public ClienteCatalogo? Catalogo {get;private set;}
    public string? Message {get;private set;}
    public string CurrentUrl=>ClienteReturnUrl.Normalize(Request.PathBase+Request.Path+Request.QueryString);
    public string PageUrl(int page)=>QueryHelpers.AddQueryString("/cliente/",Request.Query.ToDictionary(x=>x.Key,x=>(string?)x.Value.ToString(),StringComparer.OrdinalIgnoreCase).Where(x=>!string.Equals(x.Key,"pagina",StringComparison.OrdinalIgnoreCase)).Append(new KeyValuePair<string,string?>("pagina",page.ToString())).ToDictionary(x=>x.Key,x=>x.Value));
    public async Task<IActionResult> OnGetAsync(CancellationToken ct)
    {
        var gate=await access.CheckAsync(HttpContext,ct);
        if(gate.Status==401)return LocalRedirect("/cliente/acceso?returnUrl="+Uri.EscapeDataString(CurrentUrl));
        if(gate.Status!=200){Response.StatusCode=gate.Status;Message=gate.Status==403?"Sin permiso de consulta":"Servicio no disponible";return Page();}
        if(!ModelState.IsValid||Filtro.Pagina<1||Filtro.TamanoPagina is <1 or >200){Response.StatusCode=400;Message="Revisa los filtros y la página solicitada.";return Page();}
        var result=await api.CatalogoAsync(gate.Session!,Filtro,ct);
        if(result.Status==401){await access.InvalidateAsync(HttpContext);return LocalRedirect("/cliente/acceso?returnUrl="+Uri.EscapeDataString(CurrentUrl));}
        if(result.Status!=200){Response.StatusCode=result.Status;Message=result.Status switch{403=>"Sin permiso de consulta",400=>"Revisa los filtros y la página solicitada.",_=>"Servicio no disponible"};return Page();}
        Catalogo=result.Data;return Page();
    }
}
