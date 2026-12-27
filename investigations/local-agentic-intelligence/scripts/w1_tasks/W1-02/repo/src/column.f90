module column
  use hydraulics, only: dp, conductivity
  implicit none
contains
  ! One explicit step of gravity drainage in a layered column.
  !   w(k)   volumetric water content of layer k (m3 m-3), dz(k) thickness (m)
  !   infil  infiltration at the top (m s-1), dt time step (s)
  !   drain  returned: drainage out of the bottom over the step (m)
  ! Flux convention: one downward flux per interface. The flux between layers k
  ! and k+1 uses the arithmetic mean of the two layers' conductivities; the
  ! bottom boundary drains freely at the bottom layer's conductivity.
  subroutine drain_step(w, dz, infil, dt, drain)
    real(dp), intent(inout) :: w(:)
    real(dp), intent(in) :: dz(:), infil, dt
    real(dp), intent(out) :: drain
    integer :: k, n
    real(dp) :: kl(size(w)), qout(size(w)), qin(size(w))
    n = size(w)
    kl = conductivity(w)
    qin(1) = infil
    do k = 1, n - 1
      qout(k) = kl(k)
      qin(k + 1) = 0.5_dp * (kl(k) + kl(k + 1))
    end do
    qout(n) = kl(n)
    do k = 1, n
      w(k) = w(k) + dt * (qin(k) - qout(k)) / dz(k)
    end do
    drain = dt * qout(n)
  end subroutine drain_step
end module column
