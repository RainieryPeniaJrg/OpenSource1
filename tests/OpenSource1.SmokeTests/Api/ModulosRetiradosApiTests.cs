/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Net;
using System.Net.Http.Json;
using Microsoft.AspNetCore.Mvc.Testing;
using OpenSource1.SmokeTests.TestInfrastructure;

namespace OpenSource1.SmokeTests.Api;

/// <summary>
/// Task 8.2: los módulos de prueba obsoletos (entradas y configuración clave/valor) se retiraron por completo; sus rutas de la
/// API ya no existen y responden 404 a un usuario autenticado con todos los permisos.
/// </summary>
[Collection(PostgresCollection.Name)]
public sealed class ModulosRetiradosApiTests : IClassFixture<PostgresTestFixture>
{
    private readonly HttpClient _client;

    public ModulosRetiradosApiTests(PostgresTestFixture fixture)
    {
        _client = fixture.CreateFactory().CreateClient(new WebApplicationFactoryClientOptions { AllowAutoRedirect = false });
    }

    [Theory]
    [InlineData("/api/entradas")]
    [InlineData("/api/app-settings")]
    public async Task RutasRetiradas_Devuelven404(string url)
    {
        using var listado = await _client.GetAsync(url);
        Assert.Equal(HttpStatusCode.NotFound, listado.StatusCode);

        using var porClave = await _client.GetAsync($"{url}/{Guid.NewGuid()}");
        Assert.Equal(HttpStatusCode.NotFound, porClave.StatusCode);

        using var alta = await _client.PostAsJsonAsync(url, new { key = "x", value = "y", titulo = "t", tipo = "t", estado = "e" });
        Assert.Equal(HttpStatusCode.NotFound, alta.StatusCode);
    }
}
