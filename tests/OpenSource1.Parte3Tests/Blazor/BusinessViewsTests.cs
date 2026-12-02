/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
extern alias BlazorApp;
using System.Net;
using System.Text.RegularExpressions;
using BlazorApp::OpenSource1.Blazor.Components.Documento;
using Microsoft.AspNetCore.Components;
using Microsoft.AspNetCore.Components.Web;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;

namespace OpenSource1.Parte3Tests.Frontend;

public sealed class BusinessViewsTests
{
    private static async Task<string> Render<T>(Dictionary<string, object?>? parameters = null) where T : IComponent
    {
        using var provider = new ServiceCollection().AddLogging().BuildServiceProvider();
        await using var renderer = new HtmlRenderer(provider, provider.GetRequiredService<ILoggerFactory>());
        return await renderer.Dispatcher.InvokeAsync(async () =>
            WebUtility.HtmlDecode((await renderer.RenderComponentAsync<T>(ParameterView.FromDictionary(parameters ?? []))).ToHtmlString()));
    }

    [Fact]
    public async Task Error_OfreceRecuperacionEnEspanolSinConsejosDeModoDevelopment()
    {
        var html = await Render<BlazorApp::OpenSource1.Blazor.Components.Pages.Error>();
        Assert.Contains("No pudimos completar la solicitud", html);
        Assert.Contains("href=\"/\"", html);
        Assert.Contains("Volver al inicio", html);
        Assert.DoesNotContain("Development", html);
        Assert.DoesNotContain("ASPNETCORE_ENVIRONMENT", html);
    }

    [Fact]
    public async Task Totales_CeroEsImporteRealNoEstadoVacio()
    {
        var html = await Render<DocumentoTotales>(new() { ["Totales"] = new TotalesDocumento(100m, 100m, 0m, 0m, 0m, []) });
        Assert.Contains("data-testid=\"total\">0.00<", html);
        Assert.Contains("data-testid=\"total-descuentos\">100.00<", html);
        Assert.DoesNotContain("No fue posible calcular", html);
        Assert.All(Regex.Matches(html, "<th\\b[^>]*>").Cast<Match>(), head => Assert.Contains("scope=\"col\"", head.Value));
    }

    [Fact]
    public async Task Cabecera_PreservaVenderAFacturarADistintosYEscapaTexto()
    {
        var html = await Render<DocumentoCabecera>(new() { ["Campos"] = new List<CampoDocumento> {
            new("Vender a", "Cliente comprador", "/clientes/comprador"), new("Facturar a", "Cliente pagador", "/clientes/pagador") } });
        Assert.Contains("Vender a", html); Assert.Contains("Facturar a", html);
        Assert.Contains("href=\"/clientes/comprador\"", html); Assert.Contains("href=\"/clientes/pagador\"", html);
        Assert.DoesNotContain("<input", html); Assert.DoesNotContain("<button", html);
    }
}
