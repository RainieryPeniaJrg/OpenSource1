/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Moq;
using OpenSource1.Application.Data;
using OpenSource1.Application.Data.UnitOfWork;
using OpenSource1.Application.Features.DiariosInventario.Lotes;
using OpenSource1.Application.Features.DiariosInventario.Registros;
using OpenSource1.Application.Features.DiariosInventario.Registros.Commands;
using OpenSource1.Application.Features.DiariosInventario.Registros.Handlers;
using OpenSource1.Application.Services.Inventario;
using OpenSource1.Application.Services.Registro;

namespace OpenSource1.SmokeTests.Features.DiariosInventario.Registros.Handlers;

public class PostearLoteDiarioCommandHandlerTests
{
    [Fact]
    public async Task Handle_InvocadoDentroDeOtraTransaccion_Lanza()
    {
        // Ronda de corrección final de la Fase 4 (punto 2): PostearLoteDiario garantiza su propia atomicidad y NO
        // puede ejecutarse dentro de una transacción ya abierta (BeginTransactionAsync se uniría a un ámbito anidado
        // que no hace nada al salir; ver el XML doc de PostearLoteDiarioCommand). Debe fallar alto y claro, antes de
        // tocar ninguna dependencia.
        var unitOfWork = new Mock<IUnitOfWork>();
        unitOfWork.SetupGet(u => u.HayTransaccionActiva).Returns(true);

        var handler = new PostearLoteDiarioCommandHandler(
            unitOfWork.Object,
            Mock.Of<ILoteDiarioBloqueoService>(),
            Mock.Of<IRegistroLoteDiarioDatos>(),
            Mock.Of<IConversionUnidadMedidaService>(),
            Mock.Of<IRegistroMovimientosInventario>(),
            Mock.Of<IGeneradorNumeroDocumento>(),
            Mock.Of<IUsuarioActual>(),
            Mock.Of<IValidadorFechaRegistro>());

        await Assert.ThrowsAsync<InvalidOperationException>(
            () => handler.Handle(new PostearLoteDiarioCommand(Guid.NewGuid()), default));

        unitOfWork.Verify(u => u.BeginTransactionAsync(It.IsAny<CancellationToken>()), Times.Never);
    }
}
