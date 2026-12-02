/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Net;
using OpenSource1.SmokeTests.TestInfrastructure;

namespace OpenSource1.SmokeTests.Blazor;

public sealed class ReportesEmpresarialesAuthorizationTests
{
    [Theory]
    [InlineData("/reports/empresarial/ventas.pdf")]
    [InlineData("/reports/empresarial/inventario.xlsx")]
    [InlineData("/reports/empresarial/top-productos.pdf")]
    [InlineData("/reports/empresarial/cuentas-por-cobrar.xlsx")]
    public async Task DescargaDirecta_SinSesion_NoEntregaArchivo(string url)
    {
        await using var app = new BlazorSsrFactory();
        using var response = await app.Cliente(anonimo: true).GetAsync(url);
        Assert.Contains(response.StatusCode, new[] { HttpStatusCode.Unauthorized, HttpStatusCode.Redirect });
        Assert.NotEqual("application/pdf", response.Content.Headers.ContentType?.MediaType);
        Assert.NotEqual("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", response.Content.Headers.ContentType?.MediaType);
    }

    [Theory]
    [InlineData("/reporteria/empresarial")]
    [InlineData("/reports/empresarial/ventas.pdf")]
    public async Task UsuarioSinPermisos_NoConsultaNiExporta(string url)
    {
        await using var app = new BlazorSsrFactory();
        using var response = await app.Cliente(permisos: "").GetAsync(url);
        Assert.Contains(response.StatusCode, new[] { HttpStatusCode.Forbidden, HttpStatusCode.Redirect });
    }
}
