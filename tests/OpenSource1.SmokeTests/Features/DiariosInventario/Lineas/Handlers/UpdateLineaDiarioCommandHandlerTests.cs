/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Moq;
using OpenSource1.Application.Data.UnitOfWork;
using OpenSource1.Application.Features.DiariosInventario.Lineas.Commands;
using OpenSource1.Application.Features.DiariosInventario.Lineas.Handlers;
using OpenSource1.Application.Features.DiariosInventario.Lotes;
using OpenSource1.Application.Services.Inventario;
using OpenSource1.Core.Common;
using OpenSource1.Core.Entities;
using OpenSource1.Core.Entities.Inventario;
using OpenSource1.Core.Enums;
using OpenSource1.SmokeTests.TestInfrastructure;

namespace OpenSource1.SmokeTests.Features.DiariosInventario.Lineas.Handlers;

public class UpdateLineaDiarioCommandHandlerTests
{
    private static readonly DateOnly Hoy = new(2026, 9, 25);

    [Fact]
    public async Task Handle_LineaInexistente_DevuelveFallo()
    {
        var plantillas = new RepositorioEnMemoria<PlantillaDiario>();
        var lotes = new RepositorioEnMemoria<LoteDiario>();
        var lineas = new RepositorioEnMemoria<LineaDiario>();
        var unitOfWork = new Mock<IUnitOfWork>();
        unitOfWork.Setup(u => u.Repository<LineaDiario>()).Returns(lineas.Repo);

        var handler = new UpdateLineaDiarioCommandHandler(
            unitOfWork.Object, Mock.Of<ILoteDiarioBloqueoService>(), Mock.Of<IConversionUnidadMedidaService>());
        var result = await handler.Handle(
            new UpdateLineaDiarioCommand(
                Guid.NewGuid(), Hoy, Hoy, null, TipoMovimientoInventario.AjustePositivo, Guid.NewGuid(), Guid.NewGuid(), null,
                Guid.NewGuid(), 1m, 1m, null, 1),
            default);

        Assert.True(result.EsFallo);
        Assert.Equal("diario_linea.no_encontrado", result.Errores[0].Codigo);
    }

    [Fact]
    public async Task Handle_DatosValidos_EstableceLaVersionOriginalDeXminYRecalculaImporte()
    {
        var plantillas = new RepositorioEnMemoria<PlantillaDiario>();
        var plantilla = plantillas.Agregar(new PlantillaDiario { Codigo = "P", Nombre = "P", Tipo = TipoPlantillaDiario.Articulo });

        var lotes = new RepositorioEnMemoria<LoteDiario>();
        var lote = lotes.Agregar(new LoteDiario { PlantillaDiarioId = plantilla.Id, Codigo = "L1", Nombre = "Lote 1" });

        var productos = new RepositorioEnMemoria<Producto>();
        var producto = productos.Agregar(new Producto { Codigo = "PROD1", Nombre = "P1", UnidadMedidaBaseId = Guid.NewGuid(), CategoriaId = Guid.NewGuid() });

        var almacenes = new RepositorioEnMemoria<Almacen>();
        var almacen = almacenes.Agregar(new Almacen { Codigo = "A1", Nombre = "A1" });

        var unidades = new RepositorioEnMemoria<UnidadMedida>();
        var unidad = unidades.Agregar(new UnidadMedida { Codigo = "UND", Nombre = "Unidad" });

        var lineas = new RepositorioEnMemoria<LineaDiario>();
        var linea = lineas.Agregar(new LineaDiario
        {
            LoteDiarioId = lote.Id, NumeroLinea = 10000, ProductoId = producto.Id, AlmacenId = almacen.Id, UnidadMedidaId = unidad.Id,
            Cantidad = 1, TipoMovimiento = TipoMovimientoInventario.AjustePositivo, CostoUnitario = 1m, FechaRegistro = Hoy, FechaDocumento = Hoy
        });

        var conversion = new Mock<IConversionUnidadMedidaService>();
        conversion.Setup(c => c.ObtenerConversionAsync(producto.Id, unidad.Id, It.IsAny<CancellationToken>())).ReturnsAsync(Result<ConversionUnidadMedida>.Exito(new ConversionUnidadMedida(1m, 6, "UND")));

        var unitOfWork = new Mock<IUnitOfWork>();
        unitOfWork.Setup(u => u.Repository<LineaDiario>()).Returns(lineas.Repo);
        unitOfWork.Setup(u => u.Repository<LoteDiario>()).Returns(lotes.Repo);
        unitOfWork.Setup(u => u.Repository<PlantillaDiario>()).Returns(plantillas.Repo);
        unitOfWork.Setup(u => u.Repository<Producto>()).Returns(productos.Repo);
        unitOfWork.Setup(u => u.Repository<Almacen>()).Returns(almacenes.Repo);
        unitOfWork.Setup(u => u.Repository<UnidadMedida>()).Returns(unidades.Repo);
        unitOfWork.Setup(u => u.BeginTransactionAsync(It.IsAny<CancellationToken>())).ReturnsAsync(Mock.Of<IAsyncDisposable>());
        unitOfWork.Setup(u => u.CommitAsync(It.IsAny<CancellationToken>())).Returns(Task.CompletedTask);

        var loteBloqueo = new Mock<ILoteDiarioBloqueoService>();
        loteBloqueo.Setup(s => s.BloquearYObtenerEstadoAsync(lote.Id, It.IsAny<CancellationToken>())).ReturnsAsync(false);

        var handler = new UpdateLineaDiarioCommandHandler(unitOfWork.Object, loteBloqueo.Object, conversion.Object);
        var result = await handler.Handle(
            new UpdateLineaDiarioCommand(
                linea.Id, Hoy, Hoy, "DOC-2", TipoMovimientoInventario.AjustePositivo, producto.Id, almacen.Id, null, unidad.Id,
                10m, 5m, "Nueva descripción", 99),
            default);

        Assert.True(result.EsExito, result.EsFallo ? result.Errores[0].Codigo : "");
        Assert.Equal(50m, result.Valor.ImporteCosto);
        Assert.Equal(10000, result.Valor.NumeroLinea); // inmutable
        Assert.Equal(lote.Id, result.Valor.LoteDiarioId); // inmutable
        lineas.Mock.Verify(r => r.EstablecerVersionOriginal(linea, 99), Times.Once);
        unitOfWork.Verify(u => u.CommitAsync(It.IsAny<CancellationToken>()), Times.Once);
    }

    [Fact]
    public async Task Handle_LoteBloqueado_DevuelveLoteBloqueado()
    {
        // A diferencia del POST (LoteDiarioId de la URL -> 404 si no existe), aquí LoteDiarioId sale de la línea ya
        // guardada: siempre existe (FK Restrict), así que la única variante observable es el bloqueo. El bloqueo lo
        // detecta ahora ILoteDiarioBloqueoService (FOR UPDATE) ANTES de llegar a LineaDiarioReglas.
        var loteId = Guid.NewGuid();
        var lineas = new RepositorioEnMemoria<LineaDiario>();
        var linea = lineas.Agregar(new LineaDiario
        {
            LoteDiarioId = loteId, NumeroLinea = 10000, ProductoId = Guid.NewGuid(), AlmacenId = Guid.NewGuid(), UnidadMedidaId = Guid.NewGuid(),
            Cantidad = 1, TipoMovimiento = TipoMovimientoInventario.AjustePositivo, CostoUnitario = 1m, FechaRegistro = Hoy, FechaDocumento = Hoy
        });

        var unitOfWork = new Mock<IUnitOfWork>();
        unitOfWork.Setup(u => u.Repository<LineaDiario>()).Returns(lineas.Repo);
        unitOfWork.Setup(u => u.BeginTransactionAsync(It.IsAny<CancellationToken>())).ReturnsAsync(Mock.Of<IAsyncDisposable>());

        var loteBloqueo = new Mock<ILoteDiarioBloqueoService>();
        loteBloqueo.Setup(s => s.BloquearYObtenerEstadoAsync(loteId, It.IsAny<CancellationToken>())).ReturnsAsync(true);

        var handler = new UpdateLineaDiarioCommandHandler(unitOfWork.Object, loteBloqueo.Object, Mock.Of<IConversionUnidadMedidaService>());
        var result = await handler.Handle(
            new UpdateLineaDiarioCommand(
                linea.Id, Hoy, Hoy, null, TipoMovimientoInventario.AjustePositivo, Guid.NewGuid(), Guid.NewGuid(), null,
                Guid.NewGuid(), 1m, 1m, null, 1),
            default);

        Assert.True(result.EsFallo);
        Assert.Equal("diario.lote_bloqueado", result.Errores[0].Codigo);
        Assert.Equal("LoteDiarioId", result.Errores[0].Campo);
        unitOfWork.Verify(u => u.CommitAsync(It.IsAny<CancellationToken>()), Times.Never);
    }
}
