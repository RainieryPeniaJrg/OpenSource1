/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.RazorPages;
using OpenSource1.Cliente.Security;
using OpenSource1.Cliente.Services;
namespace OpenSource1.Cliente.Pages;
public sealed class ProductoModel(ClienteAccess access,ClienteApiClient api):PageModel
{
    public ClienteProducto? Producto {get;private set;}
    public string ReturnUrl {get;private set;}="/cliente/";
    public string? Message {get;private set;}
    public async Task<IActionResult> OnGetAsync(Guid id,string? returnUrl,CancellationToken ct)
    {
        ReturnUrl=ClienteReturnUrl.Normalize(returnUrl);
        var current=ClienteReturnUrl.Normalize(Request.PathBase+Request.Path+Request.QueryString);
        var gate=await access.CheckAsync(HttpContext,ct);
        if(gate.Status==401)return LocalRedirect("/cliente/acceso?returnUrl="+Uri.EscapeDataString(current));
        if(gate.Status!=200){Response.StatusCode=gate.Status;Message=gate.Status==403?"Sin permiso de consulta":"Servicio no disponible";return Page();}
        var result=await api.ProductoAsync(gate.Session!,id,ct);
        if(result.Status==401){await access.InvalidateAsync(HttpContext);return LocalRedirect("/cliente/acceso?returnUrl="+Uri.EscapeDataString(current));}
        if(result.Status!=200){Response.StatusCode=result.Status;Message=result.Status switch{404=>"Producto no encontrado",403=>"Sin permiso de consulta",_=>"Servicio no disponible"};return Page();}
        Producto=result.Data;return Page();
    }
}
