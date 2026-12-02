/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Security.Claims;
using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.RazorPages;
using OpenSource1.Cliente.Security;
namespace OpenSource1.Cliente.Pages;
public sealed class SalirModel(ClienteSessionVault vault):PageModel
{
    public IActionResult OnGet()=>StatusCode(405);
    public async Task<IActionResult> OnPostAsync()
    {
        var handle=User.FindFirstValue(ClienteAuthentication.HandleClaim);var id=User.FindFirstValue(ClaimTypes.NameIdentifier);
        if(handle is not null&&id is not null)vault.Remove(handle,id);
        await HttpContext.SignOutAsync(ClienteAuthentication.Scheme);
        Response.Cookies.Delete("AxionERP.Cliente.Antiforgery",new CookieOptions{Path="/cliente",Secure=true,HttpOnly=true,SameSite=SameSiteMode.Lax});
        return LocalRedirect("/cliente/acceso");
    }
}
