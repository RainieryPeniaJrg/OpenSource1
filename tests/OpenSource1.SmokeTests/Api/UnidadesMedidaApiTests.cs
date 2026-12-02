/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.EntityFrameworkCore;
using OpenSource1.Core.Entities;
using OpenSource1.Infrastructure.Data;
using OpenSource1.Application.Features.UnidadesMedida.Dtos;
using OpenSource1.Core.Common;
using OpenSource1.SmokeTests.TestInfrastructure;

namespace OpenSource1.SmokeTests.Api;

[Collection(PostgresCollection.Name)]
public sealed class UnidadesMedidaApiTests : IClassFixture<PostgresTestFixture>
{
    private readonly PostgresTestFixture _fixture;
    private readonly HttpClient _client;

    public UnidadesMedidaApiTests(PostgresTestFixture fixture)
    {
        _fixture = fixture;
        var factory = fixture.CreateFactory();
        _client = factory.CreateClient(new WebApplicationFactoryClientOptions { AllowAutoRedirect = false });
    }

    [Fact]
    public async Task Crud_And_Authorization_Work()
    {
        var anon = new HttpRequestMessage(HttpMethod.Get, "/api/unidades-medida");
        anon.Headers.Add("X-Test-Anonymous", "true");
        var anonymousResponse = await _client.SendAsync(anon);
        Assert.Equal(HttpStatusCode.Unauthorized, anonymousResponse.StatusCode);

        var forbiddenClient = CreateClient("Supervisor");
        var forbidden = await forbiddenClient.PostAsJsonAsync(
            "/api/unidades-medida",
            new { codigo = $"F{Guid.NewGuid():N}"[..10], nombre = "No debería crearse", decimales = 0 });
        Assert.Equal(HttpStatusCode.Forbidden, forbidden.StatusCode);

        var client = CreateClient("Administrador");
        var codigo = $"T{Guid.NewGuid():N}"[..10];
        var create = await client.PostAsJsonAsync(
            "/api/unidades-medida",
            new { codigo, nombre = "Contado", decimales = 0 });
        Assert.Equal(HttpStatusCode.Created, create.StatusCode);

        var body = await create.Content.ReadAsStringAsync();
        var created = JsonDocument.Parse(body).RootElement.GetProperty("id").GetGuid();

        var list = await client.GetAsync("/api/unidades-medida");
        Assert.Equal(HttpStatusCode.OK, list.StatusCode);
        var paged = await list.Content.ReadFromJsonAsync<PagedResult<UnidadMedidaResponse>>();
        Assert.NotNull(paged);
        Assert.Contains(paged!.Items, x => x.Id == created);
        Assert.True(paged.Total >= 1);

        Assert.Equal(HttpStatusCode.OK, (await client.GetAsync($"/api/unidades-medida/{created}")).StatusCode);

        var update = await client.PutAsJsonAsync(
            $"/api/unidades-medida/{created}",
            new { codigo, nombre = "Cajita", decimales = 2 });
        Assert.Equal(HttpStatusCode.OK, update.StatusCode);
        var updated = await update.Content.ReadFromJsonAsync<UnidadMedidaResponse>();
        Assert.Equal("Cajita", updated!.Nombre);
        Assert.Equal(2, updated.Decimales);

        Assert.Equal(HttpStatusCode.NotFound, (await client.GetAsync($"/api/unidades-medida/{Guid.NewGuid()}")).StatusCode);
        Assert.Equal(HttpStatusCode.NotFound, (await client.DeleteAsync($"/api/unidades-medida/{Guid.NewGuid()}")).StatusCode);

        Assert.Equal(HttpStatusCode.Forbidden, (await CreateClient("Supervisor").DeleteAsync($"/api/unidades-medida/{created}")).StatusCode);
        Assert.Equal(HttpStatusCode.Forbidden, (await CreateClient("Ejecutor").DeleteAsync($"/api/unidades-medida/{created}")).StatusCode);

        Assert.Equal(HttpStatusCode.NoContent, (await CreateClient("Administrador").DeleteAsync($"/api/unidades-medida/{created}")).StatusCode);
    }

    [Fact]
    public async Task Create_ConCamposInvalidos_Devuelve400ConErroresPorCampo()
    {
        var client = CreateClient("Administrador");

        var response = await client.PostAsJsonAsync(
            "/api/unidades-medida",
            new { codigo = "", nombre = "", decimales = 9 });

        Assert.Equal(HttpStatusCode.BadRequest, response.StatusCode);

        var problema = await response.Content.ReadFromJsonAsync<JsonDocument>();
        var errores = problema!.RootElement.GetProperty("errors");
        Assert.True(errores.TryGetProperty("Codigo", out _));
        Assert.True(errores.TryGetProperty("Nombre", out _));
        Assert.True(errores.TryGetProperty("Decimales", out _));
    }

    [Fact]
    public async Task Create_ConCodigoDuplicado_Devuelve409()
    {
        var client = CreateClient("Administrador");
        var codigo = $"D{Guid.NewGuid():N}"[..10];

        var primero = await client.PostAsJsonAsync(
            "/api/unidades-medida",
            new { codigo, nombre = "Original", decimales = 0 });
        Assert.Equal(HttpStatusCode.Created, primero.StatusCode);

        var duplicado = await client.PostAsJsonAsync(
            "/api/unidades-medida",
            new { codigo, nombre = "Duplicado", decimales = 0 });
        Assert.Equal(HttpStatusCode.Conflict, duplicado.StatusCode);
    }

    [Fact]
    public async Task Create_TrasBorrarElMismoCodigo_NoChocaConElIndiceUnico_YDevuelve201()
    {
        // Mismo hallazgo que ProductosApiTests: el filtro global de EF (!IsDeleted) oculta la
        // fila borrada lógicamente del chequeo de existencia; sin el índice único parcial
        // "IsDeleted = false" el INSERT de abajo chocaría contra el índice a nivel de Postgres.
        var client = CreateClient("Administrador");
        var codigo = $"B{Guid.NewGuid():N}"[..10];

        var create = await client.PostAsJsonAsync(
            "/api/unidades-medida",
            new { codigo, nombre = "Uno", decimales = 0 });
        Assert.Equal(HttpStatusCode.Created, create.StatusCode);
        var createdBody = await create.Content.ReadAsStringAsync();
        var createdId = JsonDocument.Parse(createdBody).RootElement.GetProperty("id").GetGuid();

        var delete = await client.DeleteAsync($"/api/unidades-medida/{createdId}");
        Assert.Equal(HttpStatusCode.NoContent, delete.StatusCode);

        var recreate = await client.PostAsJsonAsync(
            "/api/unidades-medida",
            new { codigo, nombre = "Dos", decimales = 0 });

        Assert.Equal(HttpStatusCode.Created, recreate.StatusCode);
        Assert.NotEqual(HttpStatusCode.InternalServerError, recreate.StatusCode);
    }

    [Fact]
    public async Task List_RespetaElTamanoDePaginaYDevuelveElTotal()
    {
        var client = CreateClient("Administrador");

        for (var i = 0; i < 3; i++)
        {
            var codigo = $"P{Guid.NewGuid():N}"[..10];
            var create = await client.PostAsJsonAsync(
                "/api/unidades-medida",
                new { codigo, nombre = $"Pag{i}", decimales = 0 });
            Assert.Equal(HttpStatusCode.Created, create.StatusCode);
        }

        var response = await client.GetAsync("/api/unidades-medida?tamanoPagina=2&pagina=1");
        Assert.Equal(HttpStatusCode.OK, response.StatusCode);

        var paged = await response.Content.ReadFromJsonAsync<PagedResult<UnidadMedidaResponse>>();
        Assert.NotNull(paged);
        Assert.Equal(2, paged!.Items.Count);
        Assert.True(paged.Total >= 3);
        Assert.True(paged.TotalPaginas >= 2);
        Assert.Equal(1, paged.Pagina);
        Assert.Equal(2, paged.TamanoPagina);
    }

    [Fact]
    public async Task List_IncluyeElCatalogoSembradoPorLaMigracion()
    {
        var client = CreateClient("Administrador");

        var response = await client.GetAsync("/api/unidades-medida?tamanoPagina=50&ordenarPor=Codigo&descendente=false");
        Assert.Equal(HttpStatusCode.OK, response.StatusCode);

        var paged = await response.Content.ReadFromJsonAsync<PagedResult<UnidadMedidaResponse>>();
        foreach (var (codigo, nombre, decimales) in UnidadesMedidaSemilla.Catalogo)
        {
            var unidad = Assert.Single(paged!.Items, x => x.Codigo == codigo);
            Assert.Equal(nombre, unidad.Nombre);
            Assert.Equal(decimales, unidad.Decimales);
        }
    }

    [Fact]
    public async Task Update_ACodigoDuplicado_Devuelve409()
    {
        var client = CreateClient("Administrador");
        var codigoA = $"A{Guid.NewGuid():N}"[..10];
        var codigoB = $"B{Guid.NewGuid():N}"[..10];

        Assert.Equal(HttpStatusCode.Created,
            (await client.PostAsJsonAsync("/api/unidades-medida", new { codigo = codigoA, nombre = "Uno", decimales = 0 })).StatusCode);
        var segunda = await client.PostAsJsonAsync("/api/unidades-medida", new { codigo = codigoB, nombre = "Dos", decimales = 0 });
        Assert.Equal(HttpStatusCode.Created, segunda.StatusCode);
        var idB = (await segunda.Content.ReadFromJsonAsync<UnidadMedidaResponse>())!.Id;

        var update = await client.PutAsJsonAsync($"/api/unidades-medida/{idB}", new { codigo = codigoA, nombre = "Dos", decimales = 0 });

        Assert.Equal(HttpStatusCode.Conflict, update.StatusCode);
    }

    [Fact]
    public async Task Delete_DeUnidadAsociadaAUnProducto_Devuelve409ConCodigoEnUsoConflicto()
    {
        var client = CreateClient("Administrador");
        var codigoUnidad = $"U{Guid.NewGuid():N}"[..10];
        var createUnidad = await client.PostAsJsonAsync("/api/unidades-medida", new { codigo = codigoUnidad, nombre = "En uso", decimales = 0 });
        Assert.Equal(HttpStatusCode.Created, createUnidad.StatusCode);
        var unidadId = (await createUnidad.Content.ReadFromJsonAsync<UnidadMedidaResponse>())!.Id;

        var createProducto = await client.PostAsJsonAsync("/api/productos", new
        {
            codigo = $"P-{Guid.NewGuid():N}", nombre = "Prod", precioVenta = 1m, stock = 1
        });
        Assert.Equal(HttpStatusCode.Created, createProducto.StatusCode);
        var productoId = JsonDocument.Parse(await createProducto.Content.ReadAsStringAsync()).RootElement.GetProperty("id").GetGuid();

        // No hay API para UnidadMedidaProducto en esta tarea (se gestiona desde Producto en la 2.9).
        await using (var contexto = new ApplicationDbContext(
            new DbContextOptionsBuilder<ApplicationDbContext>().UseNpgsql(_fixture.AppConnectionString).Options))
        {
            contexto.UnidadesMedidaProducto.Add(new UnidadMedidaProducto
            {
                ProductoId = productoId, UnidadMedidaId = unidadId, CantidadPorUnidadMedida = 12m
            });
            await contexto.SaveChangesAsync();
        }

        var delete = await client.DeleteAsync($"/api/unidades-medida/{unidadId}");

        Assert.Equal(HttpStatusCode.Conflict, delete.StatusCode);
        var problema = await delete.Content.ReadFromJsonAsync<JsonDocument>();
        Assert.True(problema!.RootElement.GetProperty("errors").TryGetProperty("Id", out _));
        // La unidad sigue existiendo.
        Assert.Equal(HttpStatusCode.OK, (await client.GetAsync($"/api/unidades-medida/{unidadId}")).StatusCode);
    }

    [Fact]
    public async Task Create_NormalizaElCodigoAMayusculas()
    {
        var client = CreateClient("Administrador");
        var codigo = $"q{Guid.NewGuid():N}"[..8];

        var create = await client.PostAsJsonAsync("/api/unidades-medida", new { codigo, nombre = "Quintal", decimales = 2 });
        Assert.Equal(HttpStatusCode.Created, create.StatusCode);

        var creada = await create.Content.ReadFromJsonAsync<UnidadMedidaResponse>();
        Assert.Equal(codigo.ToUpperInvariant(), creada!.Codigo);
    }

    [Fact]
    public async Task List_ColumnaDeOrdenNoPermitida_CaeAlOrdenPorDefectoSinRomper()
    {
        var client = CreateClient("Administrador");

        var response = await client.GetAsync(
            "/api/unidades-medida?ordenarPor=" + Uri.EscapeDataString("\"; DROP TABLE \"UnidadesMedida") + "&tamanoPagina=10");

        Assert.Equal(HttpStatusCode.OK, response.StatusCode);
        var paged = await response.Content.ReadFromJsonAsync<PagedResult<UnidadMedidaResponse>>();
        Assert.NotNull(paged);
    }

    [Fact]
    public async Task Listado_Y_GetPorId_NoDevuelvenUnaUnidadBorradaLogicamente()
    {
        // Protege el predicado "IsDeleted" = false de DapperUnidadMedidaReadRepository (lista y GET por Id).
        var client = CreateClient("Administrador");
        var marca = Guid.NewGuid().ToString("N")[..8];

        var conservada = await CrearAsync(client, $"D{marca}A");
        var borrada = await CrearAsync(client, $"D{marca}B");
        Assert.Equal(2, (await ListarPorMarcaAsync(client, marca)).Total);

        Assert.Equal(HttpStatusCode.NoContent, (await client.DeleteAsync($"/api/unidades-medida/{borrada}")).StatusCode);

        var paged = await ListarPorMarcaAsync(client, marca);
        Assert.Equal(1, paged.Total);
        Assert.Equal(conservada, Assert.Single(paged.Items).Id);
        Assert.Equal(HttpStatusCode.OK, (await client.GetAsync($"/api/unidades-medida/{conservada}")).StatusCode);
        Assert.Equal(HttpStatusCode.NotFound, (await client.GetAsync($"/api/unidades-medida/{borrada}")).StatusCode);
    }

    private static async Task<Guid> CrearAsync(HttpClient client, string codigo)
    {
        var create = await client.PostAsJsonAsync("/api/unidades-medida", new { codigo, nombre = "Borrado logico", decimales = 0 });
        Assert.Equal(HttpStatusCode.Created, create.StatusCode);
        return JsonDocument.Parse(await create.Content.ReadAsStringAsync()).RootElement.GetProperty("id").GetGuid();
    }

    private static async Task<PagedResult<UnidadMedidaResponse>> ListarPorMarcaAsync(HttpClient client, string marca)
    {
        var response = await client.GetAsync($"/api/unidades-medida?codigo={marca}");
        Assert.Equal(HttpStatusCode.OK, response.StatusCode);
        return (await response.Content.ReadFromJsonAsync<PagedResult<UnidadMedidaResponse>>())!;
    }

    private HttpClient CreateClient(string role)
    {
        var client = _client;
        client.DefaultRequestHeaders.Remove("X-Test-Anonymous");
        client.DefaultRequestHeaders.Remove("X-Test-User");
        client.DefaultRequestHeaders.Remove("X-Test-Roles");
        client.DefaultRequestHeaders.Add("X-Test-User", role.ToLowerInvariant());
        client.DefaultRequestHeaders.Add("X-Test-Roles", role);
        return client;
    }
}
