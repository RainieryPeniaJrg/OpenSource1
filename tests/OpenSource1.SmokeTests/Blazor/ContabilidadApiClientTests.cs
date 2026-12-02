/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
extern alias BlazorApp;
using System.Net;
using System.Text;
using BlazorApp::OpenSource1.Blazor.Services;
using Microsoft.Extensions.Logging.Abstractions;

namespace OpenSource1.SmokeTests.Blazor;

/// <summary><see cref="ContabilidadApiClient"/> frente a respuestas HTTP simuladas (sin API real).</summary>
public sealed class ContabilidadApiClientTests
{
    [Fact]
    public async Task Postear_200ConCuerpoNulo_EsUnErrorConMensajeClaro()
    {
        var client = Cliente(HttpStatusCode.OK, "null");

        var resultado = await client.PostearCostoInventarioAsync();

        Assert.False(resultado.Succeeded);
        Assert.Null(resultado.Valor);
        Assert.Equal("La API no devolvió el resumen del batch de costo de inventario.", resultado.Message);
    }

    [Fact]
    public async Task Postear_200ConResumen_EsExito()
    {
        var client = Cliente(HttpStatusCode.OK, """{"asientos":2,"movimientosValorContabilizados":5,"pendientes":[]}""");

        var resultado = await client.PostearCostoInventarioAsync();

        Assert.True(resultado.Succeeded);
        Assert.NotNull(resultado.Valor);
        Assert.Equal(2, resultado.Valor.Asientos);
        Assert.Equal(5, resultado.Valor.MovimientosValorContabilizados);
    }

    private static ContabilidadApiClient Cliente(HttpStatusCode estado, string cuerpo) =>
        new(new HttpClient(new RespuestaFija(estado, cuerpo)) { BaseAddress = new Uri("http://api.test/") },
            NullLogger<ContabilidadApiClient>.Instance);

    private sealed class RespuestaFija(HttpStatusCode estado, string cuerpo) : HttpMessageHandler
    {
        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken) =>
            Task.FromResult(new HttpResponseMessage(estado)
            {
                Content = new StringContent(cuerpo, Encoding.UTF8, "application/json"),
            });
    }
}
