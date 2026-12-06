#[cfg(not(feature = "async"))]
use embedded_hal::spi::{Error, SpiDevice};
#[cfg(feature = "async")]
use embedded_hal_async::spi::{Error, SpiDevice};
use paste::paste;

use crate::SegmentChar;
use crate::error::Max7219Error;
use crate::primitives::{Command, DecodeMode, Intensity, ScanLimit};
#[cfg_attr(feature = "defmt", derive(defmt::Format))]
#[derive(Debug, PartialEq, Eq, Hash)]
pub struct Max7219<SPI, const N: usize, const BUF: usize>
where
    SPI: SpiDevice,
{
    device: SPI,
    buffer: [u8; BUF],
    updated: [bool; N],
}

impl<SPI, const N: usize, const BUF: usize> Max7219<SPI, N, BUF>
where
    SPI: SpiDevice,
{
    /// Creates a new MAX7219 driver for `N` daisy-chained devices (`BUF` must
    /// be `2 * N`).
    pub const fn new(device: SPI) -> Self {
        Self {
            device,
            buffer: [0; BUF],
            updated: [false; N],
        }
    }

    /// Destroys the driver and returns the underlying SPI device.
    pub fn destroy(self) -> SPI { self.device }
}

/// Creates a new [`Max7219`] instance for `$count` daisy-chained devices.
#[macro_export]
macro_rules! max7219_new {
    ($device:expr, $count:expr) => {{
        const N: usize = $count;
        const BUF: usize = $count * 2;
        $crate::Max7219::<_, N, BUF>::new($device)
    }};
}
#[cfg(not(feature = "async"))]
macro_rules! impl_setter {
    ($name:ident, $cmd:ident, $ty:ty) => {
        paste! {
            pub const fn $name(&mut self, index: usize, value: $ty) -> Result<&mut Self, Max7219Error> {
               self.command(index, Command::$cmd, value as u8)
            }
            pub fn [<$name _checked>](
                &mut self,
                index: usize,
                value: $ty,
            ) -> Result<&mut Self, Max7219Error> {
                self.command_checked(index, Command::$cmd, value as u8)
            }
        }
    };
}
#[cfg(feature = "async")]
macro_rules! impl_setter {
    ($name:ident, $cmd:ident, $ty:ty) => {
        paste! {
            pub const fn $name(&mut self, index: usize, value: $ty) -> Result<&mut Self, Max7219Error> {
               self.command(index, Command::$cmd, value as u8)
            }
            pub async fn [<$name _checked>](
                &mut self,
                index: usize,
                value: $ty,
            ) -> Result<&mut Self, Max7219Error> {
                self.command_checked(index, Command::$cmd, value as u8).await
            }
        }
    };
}

impl<SPI, const N: usize, const BUF: usize> Max7219<SPI, N, BUF>
where
    SPI: SpiDevice,
{
    pub const fn count(&self) -> usize { N }

    pub const fn command(
        &mut self,
        index: usize,
        command: Command,
        data: u8,
    ) -> Result<&mut Self, Max7219Error> {
        if index >= N {
            return Err(Max7219Error::IndexOutOfBounds { index, bound: N });
        }
        self.buffer[2 * index] = data;
        self.buffer[2 * index + 1] = command as u8;

        self.updated[index] = true;
        Ok(self)
    }

    pub fn set_digit(
        &mut self,
        device_index: usize,
        digit_index: u8,
        data: u8,
    ) -> Result<&mut Self, Max7219Error> {
        self.command(device_index, digit_index.try_into()?, data)
    }

    pub fn set_segment_char(
        &mut self,
        device_index: usize,
        segment_index: u8,
        character: SegmentChar,
        with_dot: bool,
    ) -> Result<&mut Self, Max7219Error> {
        self.set_digit(
            device_index,
            segment_index,
            character as u8 | ((with_dot as u8) << 7),
        )
    }
}

#[cfg(not(feature = "async"))]
impl<SPI, const N: usize, const BUF: usize> Max7219<SPI, N, BUF>
where
    SPI: SpiDevice,
{
    pub fn write(&mut self) -> Result<&mut Self, Max7219Error> {
        self.device
            .write(&self.buffer)
            .map_err(|e| Max7219Error::SpiWriteError(e.kind()))?;
        self.updated.fill(false);
        Ok(self)
    }
    pub fn command_checked(
        &mut self,
        index: usize,
        command: Command,
        data: u8,
    ) -> Result<&mut Self, Max7219Error> {
        if index >= N {
            return Err(Max7219Error::IndexOutOfBounds { index, bound: N });
        }
        if self.updated[index] {
            self.write()?;
        }
        self.command(index, command, data)
    }
    impl_setter!(set_power, Power, bool);
    impl_setter!(set_decode_mode, DecodeMode, DecodeMode);
    impl_setter!(set_intensity, Intensity, Intensity);
    impl_setter!(set_scan_limit, ScanLimit, ScanLimit);
    impl_setter!(set_display_test, DisplayTest, bool);
    pub fn set_digit_checked(
        &mut self,
        device_index: usize,
        digit_index: u8,
        data: u8,
    ) -> Result<&mut Self, Max7219Error> {
        self.command_checked(device_index, digit_index.try_into()?, data)
    }
    pub fn set_segment_char_checked(
        &mut self,
        device_index: usize,
        segment_index: u8,
        character: SegmentChar,
        with_dot: bool,
    ) -> Result<&mut Self, Max7219Error> {
        self.set_digit_checked(
            device_index,
            segment_index,
            character as u8 | ((with_dot as u8) << 7),
        )
    }
}
#[cfg(feature = "async")]
impl<SPI, const N: usize, const BUF: usize> Max7219<SPI, N, BUF>
where
    SPI: SpiDevice,
{
    pub async fn write(&mut self) -> Result<&mut Self, Max7219Error> {
        self.device
            .write(&self.buffer)
            .await
            .map_err(|e| Max7219Error::SpiWriteError(e.kind()))?;
        self.updated.fill(false);
        Ok(self)
    }
    pub async fn command_checked(
        &mut self,
        index: usize,
        command: Command,
        data: u8,
    ) -> Result<&mut Self, Max7219Error> {
        if index >= N {
            return Err(Max7219Error::IndexOutOfBounds { index, bound: N });
        }
        if self.updated[index] {
            self.write().await?;
        }
        self.command(index, command, data)
    }
    impl_setter!(set_power, Power, bool);
    impl_setter!(set_decode_mode, DecodeMode, DecodeMode);
    impl_setter!(set_intensity, Intensity, Intensity);
    impl_setter!(set_scan_limit, ScanLimit, ScanLimit);
    impl_setter!(set_display_test, DisplayTest, bool);
    pub async fn set_digit_checked(
        &mut self,
        device_index: usize,
        digit_index: u8,
        data: u8,
    ) -> Result<&mut Self, Max7219Error> {
        self.command_checked(device_index, digit_index.try_into()?, data)
            .await
    }
    pub async fn set_segment_char_checked(
        &mut self,
        device_index: usize,
        segment_index: u8,
        character: SegmentChar,
        with_dot: bool,
    ) -> Result<&mut Self, Max7219Error> {
        self.set_digit_checked(
            device_index,
            segment_index,
            character as u8 | ((with_dot as u8) << 7),
        )
        .await
    }
}

#[cfg(test)]
mod tests {
    extern crate std;

    use std::vec::Vec;

    use embedded_hal::spi::{Error, ErrorKind, ErrorType, Operation};

    use super::*;
    use crate::SegmentChar;

    #[derive(Debug, Clone, Copy, Eq, PartialEq)]
    struct MockSpiError(ErrorKind);

    impl Error for MockSpiError {
        fn kind(&self) -> ErrorKind { self.0 }
    }

    #[derive(Debug, Default, Eq, PartialEq)]
    struct MockSpi {
        writes: Vec<Vec<u8>>,
        fail_with: Option<ErrorKind>,
    }

    impl ErrorType for MockSpi {
        type Error = MockSpiError;
    }

    #[cfg(not(feature = "async"))]
    impl embedded_hal::spi::SpiDevice for MockSpi {
        fn transaction(&mut self, operations: &mut [Operation<'_, u8>]) -> Result<(), Self::Error> {
            if let Some(kind) = self.fail_with {
                return Err(MockSpiError(kind));
            }
            for op in operations {
                if let Operation::Write(bytes) = op {
                    self.writes.push(bytes.to_vec());
                }
            }
            Ok(())
        }
    }

    #[cfg(feature = "async")]
    impl embedded_hal_async::spi::SpiDevice for MockSpi {
        async fn transaction(
            &mut self,
            operations: &mut [Operation<'_, u8>],
        ) -> Result<(), Self::Error> {
            if let Some(kind) = self.fail_with {
                return Err(MockSpiError(kind));
            }
            for op in operations {
                if let Operation::Write(bytes) = op {
                    self.writes.push(bytes.to_vec());
                }
            }
            Ok(())
        }
    }

    #[cfg(feature = "async")]
    fn block_on<F>(fut: F) -> F::Output
    where
        F: core::future::Future,
    {
        use core::pin::pin;
        use core::task::{Context, Poll, RawWaker, RawWakerVTable, Waker};

        const VTABLE: RawWakerVTable = RawWakerVTable::new(
            |_| RawWaker::new(core::ptr::null(), &VTABLE),
            |_| {},
            |_| {},
            |_| {},
        );
        let waker = unsafe { Waker::from_raw(RawWaker::new(core::ptr::null(), &VTABLE)) };
        let mut cx = Context::from_waker(&waker);
        let mut fut = pin!(fut);
        loop {
            if let Poll::Ready(out) = fut.as_mut().poll(&mut cx) {
                return out;
            }
        }
    }

    #[test]
    fn segment_char_try_from_valid_and_invalid() {
        assert_eq!(SegmentChar::try_from('7'), Ok(SegmentChar::Seven));
        assert_eq!(
            SegmentChar::try_from('Z'),
            Err(Max7219Error::InvalidSegmentChar('Z'))
        );
    }

    #[cfg(not(feature = "async"))]
    #[test]
    fn max7219_sync_commands_bounds_and_flush() {
        let mut max = max7219_new!(MockSpi::default(), 2);
        assert_eq!(max.count(), 2);

        // Out-of-bounds must return Err instead of panicking.
        assert_eq!(
            max.command(2, Command::Power, 1),
            Err(Max7219Error::IndexOutOfBounds { index: 2, bound: 2 })
        );
        assert_eq!(
            max.command_checked(2, Command::Power, 1),
            Err(Max7219Error::IndexOutOfBounds { index: 2, bound: 2 })
        );

        max.set_intensity_checked(0, Intensity::L8).unwrap();
        max.set_segment_char_checked(1, 0, SegmentChar::Seven, true)
            .unwrap();
        // Writing to index 0 again auto-flushes the buffered frame first.
        max.set_power_checked(0, true).unwrap();
        max.write().unwrap();

        let spi = max.destroy();
        assert_eq!(
            spi.writes,
            std::vec![
                std::vec![0x07, Command::Intensity as u8, 0x87, Command::Digit0 as u8],
                std::vec![0x01, Command::Power as u8, 0x87, Command::Digit0 as u8],
            ]
        );
    }

    #[cfg(feature = "async")]
    #[test]
    fn max7219_async_commands_and_flush() {
        block_on(async {
            let mut max = max7219_new!(MockSpi::default(), 1);
            max.set_intensity_checked(0, Intensity::L4).await.unwrap();
            max.set_digit_checked(0, 0, 0x55).await.unwrap();
            max.write().await.unwrap();

            let spi = max.destroy();
            assert_eq!(
                spi.writes,
                std::vec![
                    std::vec![0x03, Command::Intensity as u8],
                    std::vec![0x55, Command::Digit0 as u8],
                ]
            );
        });
    }
}
