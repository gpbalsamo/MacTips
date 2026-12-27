module budget
  use hydraulics, only: dp
  implicit none
contains
  ! Total water stored in the column (m)
  pure function storage(w, dz) result(s)
    real(dp), intent(in) :: w(:), dz(:)
    real(dp) :: s
    s = sum(w * dz)
  end function storage
end module budget
