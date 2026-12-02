/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using MediatR;
using OpenSource1.Application.Data;
using OpenSource1.Application.Data.UnitOfWork;
using OpenSource1.Application.Services.Clientes;
using OpenSource1.Application.Services.Contabilidad;
using OpenSource1.Application.Services.Registro;
using OpenSource1.Core.Common;
using OpenSource1.Core.Entities.Clientes;
using OpenSource1.Core.Entities.Contabilidad;
using OpenSource1.Core.Enums;

namespace OpenSource1.Application.Features.Cobros;

/// <summary>
/// Registro de un pago de cliente (Task 6.5). Todo en UNA transacción de <see cref="IUnitOfWork"/>: un <c>Result</c> fallido o una
/// excepción deshacen todo, incluido el número de la serie configurada para el tipo <c>Cobro</c>, que así no deja huecos.
/// <list type="number">
/// <item>Validación de la entrada (importe, fecha, descripción) sin transacción.</item>
/// <item>Socio (<c>FOR SHARE</c>): existe y no está bloqueado <c>Todo</c>; fecha de registro permitida (Task 8.5); cuenta de caja/banco válida; CxC derivada del grupo de
/// cliente contable VIGENTE del socio (<see cref="IDerivadorCuentas.CuentaCxCAsync"/>, D4). Todos los errores juntos y ANTES de
/// escribir: un fallo no intenta un solo INSERT.</item>
/// <item>Número de la serie configurada para <c>Cobro</c>, movimiento Pago (<c>ImporteOriginal = −importe</c>, CxC y grupo congelados) con su detalle Pago y
/// asiento débito caja / crédito CxC (<see cref="TipoDocumentoContable.Cobro"/>, origen <see cref="TipoOrigenMovimiento.Cobro"/>,
/// clave = número del cobro, ambas patas con el socio del pago).</item>
/// </list>
/// <para>
/// Orden de locks (subconjunto del global): socio (<c>FOR SHARE</c>) → serie de <c>Cobro</c> (<c>FOR SHARE</c>) y su línea → cuentas (<c>FOR SHARE</c>,
/// orden de Id, dentro de <see cref="IRegistroContable"/>) → libro contable (advisory lock <c>libro-contable</c>) → serie de
/// <c>AsientoContable</c> y su línea. No bloquea movimientos de cliente existentes (solo inserta uno nuevo).
/// </para>
/// </summary>
public sealed class RegistrarPagoClienteCommandHandler(
    IUnitOfWork unitOfWork,
    ICobroDatos datos,
    IDerivadorCuentas derivador,
    IRegistroMovimientosCliente registroClientes,
    IRegistroContable registroContable,
    IGeneradorNumeroDocumento generadorNumero,
    IValidadorFechaRegistro validadorFecha)
    : IRequestHandler<RegistrarPagoClienteCommand, Result<ResultadoPagoCliente>>
{
    private const int LongitudNumero = 20;
    private const int LongitudDescripcion = 200;

    public async Task<Result<ResultadoPagoCliente>> Handle(RegistrarPagoClienteCommand request, CancellationToken cancellationToken)
    {
        if (unitOfWork.HayTransaccionActiva)
        {
            throw new InvalidOperationException(
                "RegistrarPagoCliente debe ejecutarse fuera de otra transacción: garantiza su propia atomicidad.");
        }

        var errores = new List<Error>();
        if (!CobroReglas.ImporteValido(request.Importe))
        {
            errores.Add(CobroReglas.ImporteInvalido("El importe del pago"));
        }

        if (request.FechaRegistro == default)
        {
            errores.Add(new Error("cobro.fecha_invalida", "La fecha de registro del pago es obligatoria.", "FechaRegistro"));
        }

        if (request.Descripcion is { Length: > LongitudDescripcion })
        {
            errores.Add(new Error(
                "cobro.descripcion_invalida", $"La descripción admite como máximo {LongitudDescripcion} caracteres.", "Descripcion"));
        }

        if (errores.Count > 0)
        {
            return Fallo([.. errores]);
        }

        // Sin CommitAsync, salir del "await using" deshace la transacción y libera los bloqueos.
        await using var transaccion = await unitOfWork.BeginTransactionAsync(cancellationToken);

        // Socio (compartido hasta el commit) y, antes de escribir, la cuenta de caja y la CxC.
        var socio = (await datos.BloquearSociosAsync([request.SocioNegocioId], cancellationToken)).SingleOrDefault();
        if (socio is null)
        {
            errores.Add(new Error("cobro.socio_invalido", "El cliente del pago no existe.", "SocioNegocioId"));
        }
        else if (socio.Bloqueado == BloqueoSocioNegocio.Todo)
        {
            errores.Add(new Error(
                "cobro.socio_bloqueado", "El cliente está bloqueado para todo: no se le pueden registrar cobros.", "SocioNegocioId"));
        }

        // Fechas de registro permitidas (Task 8.5), antes de escribir y dentro de la transacción.
        errores.AddRange((await validadorFecha.ValidarAsync(request.FechaRegistro, cancellationToken)).Errores);

        var cuentaCajaId = request.CuentaCajaId ?? CuentaContableIds.Caja;
        var caja = await unitOfWork.Repository<CuentaContable>().FirstOrDefaultAsync(x => x.Id == cuentaCajaId, cancellationToken: cancellationToken);
        if (caja is null || caja.TipoCuenta != TipoCuentaContable.Posteo || caja.Bloqueada || !caja.PosteoDirecto)
        {
            errores.Add(new Error(
                "cobro.cuenta_invalida",
                "La cuenta de caja/banco no existe o no admite captura directa: debe ser de posteo, no bloqueada y de posteo directo.",
                "CuentaCajaId"));
        }

        var cuentaCxCId = Guid.Empty;
        if (socio is not null && socio.Bloqueado != BloqueoSocioNegocio.Todo)
        {
            var cxc = await derivador.CuentaCxCAsync(socio.GrupoClienteContableId, cancellationToken);
            if (!cxc.TryObtenerValor(out cuentaCxCId))
            {
                errores.Add(cxc.Errores[0] with { Campo = "SocioNegocioId" });
            }
            else if (cuentaCxCId == cuentaCajaId)
            {
                errores.Add(new Error(
                    "cobro.cuenta_invalida", "La cuenta de caja/banco no puede ser la cuenta por cobrar del cliente.", "CuentaCajaId"));
            }
        }

        if (errores.Count > 0)
        {
            return Fallo([.. errores]);
        }

        // Número del cobro con la serie configurada para Cobro (FOR UPDATE de su línea; se deshace con todo lo demás).
        var numeroResultado = await generadorNumero.SiguientePorTipoAsync(
            TipoDocumentoSerie.Cobro, DateOnly.FromDateTime(DateTime.UtcNow), cancellationToken);
        if (!numeroResultado.TryObtenerValor(out var generado))
        {
            return Result<ResultadoPagoCliente>.Fallo(numeroResultado);
        }

        var numero = generado.Numero;

        if (numero.Length > LongitudNumero)
        {
            return Fallo(new Error("cobro.serie_invalida", $"El número de cobro generado supera los {LongitudNumero} caracteres."));
        }

        var fechaDocumento = request.FechaDocumento ?? request.FechaRegistro;
        var descripcion = string.IsNullOrWhiteSpace(request.Descripcion) ? $"Cobro {numero}" : request.Descripcion.Trim();

        var movimiento = await registroClientes.RegistrarAsync(new MovimientoClienteSolicitud(
            socio!.Id,
            request.FechaRegistro,
            fechaDocumento,
            fechaDocumento,
            TipoDocumentoCliente.Pago,
            numero,
            descripcion,
            -request.Importe,
            socio.GrupoClienteContableId!.Value,
            cuentaCxCId,
            TipoOrigenMovimiento.Cobro,
            numero), cancellationToken);
        if (!movimiento.TryObtenerValor(out var registrado))
        {
            return Result<ResultadoPagoCliente>.Fallo(movimiento);
        }

        var asiento = await registroContable.RegistrarAsync(new AsientoContable(
            request.FechaRegistro,
            fechaDocumento,
            TipoDocumentoContable.Cobro,
            numero,
            descripcion,
            TipoOrigenMovimiento.Cobro,
            numero,
            [
                new LineaAsiento(cuentaCajaId, request.Importe, descripcion, socio.Id),
                new LineaAsiento(cuentaCxCId, -request.Importe, descripcion, socio.Id),
            ]), cancellationToken);
        if (!asiento.TryObtenerValor(out var asientoRegistrado))
        {
            return Result<ResultadoPagoCliente>.Fallo(asiento);
        }

        await unitOfWork.CommitAsync(cancellationToken);

        return Result<ResultadoPagoCliente>.Exito(
            new ResultadoPagoCliente(numero, registrado.MovimientoClienteId, asientoRegistrado.NumeroRegistro));
    }

    private static Result<ResultadoPagoCliente> Fallo(params Error[] errores) => Result<ResultadoPagoCliente>.Fallo(errores);
}
