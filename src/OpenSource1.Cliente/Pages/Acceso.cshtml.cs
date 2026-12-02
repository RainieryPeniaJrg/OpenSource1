/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.ComponentModel.DataAnnotations;
using System.Security.Claims;
using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.RazorPages;
using OpenSource1.Application.Services.Auth.Dtos;
using OpenSource1.Cliente.Security;
using OpenSource1.Cliente.Services;
namespace OpenSource1.Cliente.Pages;
public sealed class AccesoModel(ClienteApiClient api,ClienteSessionVault vault) : PageModel
{
    [BindProperty,Required,MaxLength(256)]public string UserNameOrEmail {get;set;}="";
    [BindProperty,Required,MaxLength(100)]public string Password {get;set;}="";
    [BindProperty(SupportsGet=true)]public string? ReturnUrl {get;set;}
    public string? Message {get;private set;}
    public void OnGet()=>ReturnUrl=ClienteReturnUrl.Normalize(ReturnUrl);
    public async Task<IActionResult> OnPostAsync(CancellationToken ct)
    {
        ReturnUrl=ClienteReturnUrl.Normalize(ReturnUrl);
        if(!ModelState.IsValid){Password="";ModelState.Remove(nameof(Password));Message="Indica usuario y contraseña válidos.";Response.StatusCode=400;return Page();}
        var login=await api.LoginAsync(new LoginRequest{UserNameOrEmail=UserNameOrEmail,Password=Password},ct);
        Password="";ModelState.Remove(nameof(Password));
        if(login.Status!=200||login.Data is null)
        {
            Response.StatusCode=login.Status is 400 or 401?401:503;
            Message=Response.StatusCode==401?"No se pudo iniciar sesión. Revisa tus credenciales.":"Servicio no disponible. Inténtalo de nuevo.";return Page();
        }
        ClienteSession? session=null;
        try
        {
            // Old handle comes ONLY from the authenticated, vault-validated ticket, never model binding.
            var old=User.Identity?.IsAuthenticated==true?User.FindFirstValue(ClienteAuthentication.HandleClaim):null;
            session=vault.Rotate(old,login.Data.UserId,login.Data.AccessToken,login.Data.ExpiresAtUtc);
            var principal=new ClaimsPrincipal(new ClaimsIdentity([new(ClaimTypes.NameIdentifier,session.UserId),new(ClienteAuthentication.HandleClaim,session.Handle)],ClienteAuthentication.Scheme));
            await HttpContext.SignInAsync(ClienteAuthentication.Scheme,principal,new AuthenticationProperties{IsPersistent=true,AllowRefresh=false,ExpiresUtc=session.ExpiresAtUtc});
            return LocalRedirect(ReturnUrl);
        }
        catch(ClienteRotationConflictException){Response.StatusCode=409;Message="Otro acceso cambió esta sesión. Recarga antes de volver a entrar.";}
        catch(ClienteVaultFullException){Response.StatusCode=503;Message="Servicio no disponible. Inténtalo de nuevo.";}
        catch(Exception){if(session is not null)vault.Remove(session.Handle,session.UserId);Response.StatusCode=503;Message="Servicio no disponible. Inténtalo de nuevo.";}
        return Page();
    }
}
