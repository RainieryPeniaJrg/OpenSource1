/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using OpenSource1.Infrastructure.Bootstrap;
using OpenSource1.Parte3Tests.TestInfrastructure;

namespace OpenSource1.Parte3Tests.Api;

[Collection(Parte3Collection.Name)]
public sealed class Parte3RoutesTests(Parte3Fixture fixture)
{
    [Fact]
    public async Task CincoRutasLiterales_ConservanCatalogoYMaestro_ExigenJwt()
    {
        await using var lab = new Parte3Database(fixture);
        await lab.MigrateAsync(); await lab.SeedAsync();
        await using var factory = new Parte3ApiFactory(lab);
        using var client = await factory.Authenticated();
        // Reachable controls prove the factory/real JWT before probing the newly required route.
        Assert.Equal(HttpStatusCode.OK, (await client.GetAsync("/api/productos")).StatusCode);
        Assert.Equal(HttpStatusCode.OK, (await client.GetAsync($"/api/productos/{SeedManifest.Product}")).StatusCode);
        Assert.Equal(HttpStatusCode.OK, (await client.GetAsync($"/api/clientes/{SeedManifest.Client}")).StatusCode);
        Assert.Equal(HttpStatusCode.NotFound, (await client.GetAsync($"/api/clientes/{Guid.NewGuid()}")).StatusCode);
        Assert.Equal(HttpStatusCode.NotFound, (await client.GetAsync("/api/facturas/FV-INEXISTENTE")).StatusCode);
        using var anonymous = factory.Anonymous();
        Assert.Equal(HttpStatusCode.Unauthorized, (await anonymous.GetAsync($"/api/clientes/{SeedManifest.Client}")).StatusCode);
        Assert.Equal(HttpStatusCode.Unauthorized, (await anonymous.GetAsync("/api/facturas/FV-INEXISTENTE")).StatusCode);
        Assert.Equal(HttpStatusCode.Unauthorized, (await Parte3ApiFactory.PostSale(anonymous, Parte3ApiFactory.Sale())).StatusCode);
    }

    [Theory]
    [InlineData("admin", HttpStatusCode.Created)]
    [InlineData("supervisor", HttpStatusCode.Created)]
    [InlineData("vendedor", HttpStatusCode.Created)]
    [InlineData("ejecutor", HttpStatusCode.Forbidden)]
    public async Task Venta_RespetaMatrizDeRoles_SinConcederCanModifyGlobal(string role, HttpStatusCode status)
    {
        await using var lab = new Parte3Database(fixture);
        await lab.MigrateAsync(); await lab.SeedAsync();
        await using var factory = new Parte3ApiFactory(lab);
        using var client = await factory.Authenticated(role);
        Assert.Equal(HttpStatusCode.OK, (await client.GetAsync($"/api/productos/{SeedManifest.Product}")).StatusCode);
        Assert.Equal(status, (await Parte3ApiFactory.PostSale(client, Parte3ApiFactory.Sale())).StatusCode);
        if (role == "vendedor") Assert.Equal(HttpStatusCode.Forbidden, (await client.GetAsync("/api/users")).StatusCode);
        if (role == "supervisor")
            Assert.Equal(HttpStatusCode.Forbidden,
                (await client.PostAsJsonAsync("/api/facturas-venta/borradores", new { clienteId = SeedManifest.Client })).StatusCode);
    }
}
