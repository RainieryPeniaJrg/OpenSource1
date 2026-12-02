/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Moq;
using OpenSource1.Application.Services.Inventario;
using OpenSource1.Application.Data.Repositories;
using OpenSource1.Application.Data.UnitOfWork;
using OpenSource1.Application.Features.Almacenes.Commands;
using OpenSource1.Application.Features.Almacenes.Handlers;
using OpenSource1.Core.Entities;
using OpenSource1.Core.Entities.Contabilidad;
using OpenSource1.Core.Entities.Inventario;
using OpenSource1.SmokeTests.TestInfrastructure;

namespace OpenSource1.SmokeTests.Features.Almacenes.Handlers;

public class DeleteAlmacenCommandHandlerTests
{
    [Fact]
    public async Task Handle_ReturnsFallo_WhenAlmacenDoesNotExist()
    {
        var repo = new Mock<IGenericRepository<Almacen>>();
        repo.Setup(r => r.GetByIdAsync(It.IsAny<object[]>(), It.IsAny<CancellationToken>())).ReturnsAsync((Almacen?)null);
        var unitOfWork = new Mock<IUnitOfWork>();
        unitOfWork.Setup(u => u.Repository<Almacen>()).Returns(repo.Object);

        var handler = new DeleteAlmacenCommandHandler(unitOfWork.Object, new Mock<IRegistroMovimientosInventario>().Object);
        var result = await handler.Handle(new DeleteAlmacenCommand(Guid.NewGuid()), default);

        Assert.True(result.EsFallo);
        Assert.Contains(result.Errores, e => e.Codigo == "almacen.no_encontrado");
    }

    [Fact]
    public async Task Handle_RemovesAndSaves_WhenAlmacenExistsAndNoEsPredeterminadoYSinMovimientos()
    {
        var entity = new Almacen { Codigo = "COD", Nombre = "Test", EsPredeterminado = false };
        var repo = new Mock<IGenericRepository<Almacen>>();
        repo.Setup(r => r.GetByIdAsync(It.IsAny<object[]>(), It.IsAny<CancellationToken>())).ReturnsAsync(entity);
        var unitOfWork = new Mock<IUnitOfWork>();
        unitOfWork.Setup(u => u.Repository<Almacen>()).Returns(repo.Object);
        unitOfWork.Setup(u => u.Repository<MovimientoProducto>()).Returns(SinMovimientos());
        unitOfWork.Setup(u => u.Repository<SetupInventario>()).Returns(new RepositorioEnMemoria<SetupInventario>().Repo);
        unitOfWork.Setup(u => u.SaveChangesAsync(It.IsAny<CancellationToken>())).ReturnsAsync(1);

        var handler = new DeleteAlmacenCommandHandler(unitOfWork.Object, new Mock<IRegistroMovimientosInventario>().Object);
        var result = await handler.Handle(new DeleteAlmacenCommand(entity.Id), default);

        Assert.True(result.EsExito);
        repo.Verify(r => r.Remove(entity), Times.Once);
        unitOfWork.Verify(u => u.CommitAsync(It.IsAny<CancellationToken>()), Times.Once);
    }

    [Fact]
    public async Task Handle_ReturnsConflicto_WhenAlmacenEsElPredeterminado()
    {
        var entity = new Almacen { Codigo = "COD", Nombre = "Test", EsPredeterminado = true };
        var repo = new Mock<IGenericRepository<Almacen>>();
        repo.Setup(r => r.GetByIdAsync(It.IsAny<object[]>(), It.IsAny<CancellationToken>())).ReturnsAsync(entity);
        var unitOfWork = new Mock<IUnitOfWork>();
        unitOfWork.Setup(u => u.Repository<Almacen>()).Returns(repo.Object);

        var handler = new DeleteAlmacenCommandHandler(unitOfWork.Object, new Mock<IRegistroMovimientosInventario>().Object);
        var result = await handler.Handle(new DeleteAlmacenCommand(entity.Id), default);

        Assert.True(result.EsFallo);
        Assert.Equal("almacen.conflicto", result.Errores[0].Codigo);
        repo.Verify(r => r.Remove(It.IsAny<Almacen>()), Times.Never);
        unitOfWork.Verify(u => u.CommitAsync(It.IsAny<CancellationToken>()), Times.Never);
    }

    [Fact]
    public async Task Handle_ReturnsConflicto_WhenAlmacenTieneMovimientosDeInventario()
    {
        // Guarda añadida en la Task 3.3: el libro de inventario (append-only, sin FK-cascade de borrado)
        // impide que un almacén con movimientos desaparezca, aunque no sea el predeterminado.
        var entity = new Almacen { Codigo = "COD", Nombre = "Test", EsPredeterminado = false };
        var repo = new Mock<IGenericRepository<Almacen>>();
        repo.Setup(r => r.GetByIdAsync(It.IsAny<object[]>(), It.IsAny<CancellationToken>())).ReturnsAsync(entity);
        var unitOfWork = new Mock<IUnitOfWork>();
        unitOfWork.Setup(u => u.Repository<Almacen>()).Returns(repo.Object);

        var movimiento = new MovimientoProducto
        {
            ProductoId = Guid.NewGuid(),
            AlmacenId = entity.Id,
            ClaveOrigen = "TEST",
            CreatedBy = "test"
        };
        var movimientoRepo = new Mock<IGenericRepository<MovimientoProducto>>();
        movimientoRepo
            .Setup(r => r.FirstOrDefaultAsync(It.IsAny<System.Linq.Expressions.Expression<Func<MovimientoProducto, bool>>>(), It.IsAny<bool>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(movimiento);
        unitOfWork.Setup(u => u.Repository<MovimientoProducto>()).Returns(movimientoRepo.Object);

        var handler = new DeleteAlmacenCommandHandler(unitOfWork.Object, new Mock<IRegistroMovimientosInventario>().Object);
        var result = await handler.Handle(new DeleteAlmacenCommand(entity.Id), default);

        Assert.True(result.EsFallo);
        Assert.Equal("almacen.conflicto", result.Errores[0].Codigo);
        repo.Verify(r => r.Remove(It.IsAny<Almacen>()), Times.Never);
        unitOfWork.Verify(u => u.CommitAsync(It.IsAny<CancellationToken>()), Times.Never);
    }

    [Fact]
    public async Task Handle_ReturnsConflicto_WhenAlmacenLoUsaUnSetupDeInventarioVivo()
    {
        var entity = new Almacen { Codigo = "COD", Nombre = "Test", EsPredeterminado = false };
        var repo = new Mock<IGenericRepository<Almacen>>();
        repo.Setup(r => r.GetByIdAsync(It.IsAny<object[]>(), It.IsAny<CancellationToken>())).ReturnsAsync(entity);
        var setups = new RepositorioEnMemoria<SetupInventario>();
        setups.Agregar(new SetupInventario { AlmacenId = entity.Id, GrupoInventarioId = Guid.NewGuid() });
        var unitOfWork = new Mock<IUnitOfWork>();
        unitOfWork.Setup(u => u.Repository<Almacen>()).Returns(repo.Object);
        unitOfWork.Setup(u => u.Repository<MovimientoProducto>()).Returns(SinMovimientos());
        unitOfWork.Setup(u => u.Repository<SetupInventario>()).Returns(setups.Repo);

        var handler = new DeleteAlmacenCommandHandler(unitOfWork.Object, new Mock<IRegistroMovimientosInventario>().Object);
        var result = await handler.Handle(new DeleteAlmacenCommand(entity.Id), default);

        Assert.Contains(result.Errores, e => e.Codigo == "almacen.conflicto");
        repo.Verify(r => r.Remove(It.IsAny<Almacen>()), Times.Never);

        // Un setup borrado lógicamente no cuenta.
        setups.Datos[0].IsDeleted = true;
        unitOfWork.Setup(u => u.SaveChangesAsync(It.IsAny<CancellationToken>())).ReturnsAsync(1);
        Assert.True((await handler.Handle(new DeleteAlmacenCommand(entity.Id), default)).EsExito);
    }

    private static IGenericRepository<MovimientoProducto> SinMovimientos()
    {
        var repo = new Mock<IGenericRepository<MovimientoProducto>>();
        repo
            .Setup(r => r.FirstOrDefaultAsync(It.IsAny<System.Linq.Expressions.Expression<Func<MovimientoProducto, bool>>>(), It.IsAny<bool>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync((MovimientoProducto?)null);
        return repo.Object;
    }
}
