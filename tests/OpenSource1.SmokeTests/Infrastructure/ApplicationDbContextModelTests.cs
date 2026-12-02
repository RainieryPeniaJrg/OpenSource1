/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Microsoft.EntityFrameworkCore;
using OpenSource1.Infrastructure.Data;

namespace OpenSource1.SmokeTests.Infrastructure;

/// <summary>
/// Red permanente para el defecto de la Task 1.5c: fuerza la construcción real del modelo de
/// EF Core sin abrir conexión ni requerir Docker. Si un value object usado en un
/// <c>ComplexProperty</c> vuelve a tener un constructor con parámetros que EF no puede enlazar,
/// este test falla en la misma ronda en que se introduce el defecto, en vez de descubrirse solo
/// cuando la API intenta arrancar contra una base de datos real.
/// </summary>
public sealed class ApplicationDbContextModelTests
{
    [Fact]
    public void ElModeloDeApplicationDbContext_SeConstruyeSinErrores()
    {
        var options = new DbContextOptionsBuilder<ApplicationDbContext>()
            .UseNpgsql("Host=localhost;Database=validacion_de_modelo_solamente")
            .Options;

        using var contexto = new ApplicationDbContext(options);

        // Fuerza la construcción del modelo sin abrir conexión.
        var modelo = contexto.Model;

        Assert.NotNull(modelo);
        Assert.NotNull(modelo.FindEntityType(typeof(OpenSource1.Core.Entities.SocioNegocio)));
        Assert.NotNull(modelo.FindEntityType(typeof(OpenSource1.Core.Entities.Producto)));
    }
}
